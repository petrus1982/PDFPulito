"""Conservative scan restoration and proportional, physical page geometry.

All spatial analysis uses bounded thumbnails or strips; no extra dependencies.
"""
from __future__ import annotations
import math
import numpy as np
from PIL import Image, ImageFilter, ImageOps

PAPER_MM={"A3":(297,420),"A4":(210,297),"A5":(148,210)}
MM_TO_PT=72/25.4

def dark_border_box(im):
    """Find narrow, nearly solid dark bands touching the outside edge.

    Inspect the central 80% of each edge, require a dark-to-light transition,
    never crop more than 12% of either dimension per edge. A broad/full-bleed
    dark region is not considered a removable scanner border.
    """
    probe=ImageOps.grayscale(im)
    probe.thumbnail((1200,1200),Image.Resampling.BOX)
    a=np.asarray(probe)
    h,w=a.shape
    if min(h,w)<40: return (0,0,*im.size)
    def depth(lines):
        n,m=lines.shape
        center=lines[:,round(.10*m):round(.90*m)]
        coverage=(center<=105).mean(axis=1)
        cap=max(2,int(n*.12))
        # Demand a contiguous dark band directly touching the edge.
        i=0
        while i<=cap and coverage[i]>=.92: i+=1
        if not 2<=i<=cap: return 0
        # A clearly lighter interior is required. Mixed/photo edges remain.
        window=coverage[i:min(n,i+max(3,round(n*.012)))]
        if len(window)<3 or float(np.mean(window))>.35: return 0
        return i
    top=depth(a); bottom=depth(a[::-1]); left=depth(a.T); right=depth(a.T[::-1])
    sx=im.width/w; sy=im.height/h
    # Refine the thumbnail boundary on narrow original-resolution strips.
    # This avoids a leftover one-pixel black line from resampling. Only
    # contiguous mostly-dark rows/columns in the estimated band are removed.
    def refine(edge,estimate,scale):
        if not estimate: return 0
        size=im.height if edge in ("top","bottom") else im.width
        cap=int(size*.12)
        lo=max(0,int(estimate*scale)-math.ceil(3*scale))
        hi=min(cap+1,int(estimate*scale)+math.ceil(3*scale)+1)
        if edge=="top": strip=im.crop((0,lo,im.width,hi))
        elif edge=="bottom": strip=im.crop((0,im.height-hi,im.width,im.height-lo))
        elif edge=="left": strip=im.crop((lo,0,hi,im.height))
        else: strip=im.crop((im.width-hi,0,im.width-lo,im.height))
        data=np.asarray(ImageOps.grayscale(strip))
        if edge=="bottom": data=data[::-1]
        elif edge=="left": data=data.T
        elif edge=="right": data=data.T[::-1]
        m=data.shape[1]
        dark=(data[:,round(.10*m):round(.90*m)]<190).mean(axis=1)
        i=0
        while i<len(dark) and dark[i]>=.92: i+=1
        if i==len(dark) or lo+i>cap: return round(estimate*scale)
        return lo+i
    return (refine("left",left,sx),refine("top",top,sy),
            im.width-refine("right",right,sx),im.height-refine("bottom",bottom,sy))

def suppress_shadows(im,strength):
    """Estimate broad paper illumination with a small grayscale upper envelope."""
    if not strength: return im
    proxy=ImageOps.grayscale(im)
    proxy.thumbnail((512,512),Image.Resampling.BOX)
    # Large light regions provide estimates; smoothing reduces haloing.
    bg=proxy.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(8))
    bg=bg.resize(im.size,Image.Resampling.BILINEAR)
    out=Image.new(im.mode,im.size)
    for y in range(0,im.height,192):
        box=(0,y,im.width,min(im.height,y+192))
        v=np.asarray(im.crop(box),dtype=np.float32)
        illum=np.asarray(bg.crop(box),dtype=np.float32)
        # Limit gain to 1.8: avoid amplifying very dark regions excessively.
        gain=np.minimum(1.8,255/np.maximum(illum,142))-1
        if im.mode=="RGB":
            chroma=v.max(axis=2)-v.min(axis=2)
            # Saturated inks/photos get less correction.
            gain=(gain*np.clip(1-chroma/140,.15,1))[:,:,None]
        v*=1+gain*(strength/100)
        out.paste(Image.fromarray(np.uint8(np.clip(v+.5,0,255))),(0,y))
    return out

def remove_isolated_spots(im,dpi):
    """Remove only tiny, isolated dark neutral spots on light paper.

    A bounded integral-image neighborhood counts nearby dark pixels; a
    candidate is rejected near other dark marks and on colored/dark paper.
    The limit scales with sampling DPI. Intended for text scans, not photos.
    """
    gray=ImageOps.grayscale(im)
    # At most ~0.17 mm square (one or a few pixels at common scan DPIs).
    max_area=max(1,min(16,round((dpi*.17/25.4)**2)))
    radius=max(3,min(24,round(dpi*.8/25.4)))
    brighten=gray.filter(ImageFilter.MaxFilter(5 if dpi>=400 else 3))
    out=im.copy(); removed=0
    for top in range(0,im.height,160):
        end=min(im.height,top+160)
        # Black count includes a full safety halo, including adjacent tiles.
        a=max(0,top-radius); b=min(im.height,end+radius)
        dark=np.asarray(gray.crop((0,a,im.width,b)))<135
        padded=np.pad(dark,((max(0,radius-top),max(0,end+radius-im.height)),(radius,radius)),constant_values=True)
        integral=np.pad(padded.astype(np.int32),((1,0),(1,0)))
        integral=integral.cumsum(0,dtype=np.int32).cumsum(1,dtype=np.int32)
        k=2*radius+1
        counts=integral[k:,k:]-integral[:-k,k:]-integral[k:,:-k]+integral[:-k,:-k]
        src=np.array(im.crop((0,top,im.width,end)))
        g=np.asarray(gray.crop((0,top,im.width,end)))
        bg=np.asarray(brighten.crop((0,top,im.width,end)))
        mask=(g<135)&(counts<=max_area)&(bg>=205)
        if im.mode=="RGB":
            mask&=(src.max(axis=2)-src.min(axis=2)<25)
            src[mask]=bg[mask,None]
        else:
            src[mask]=bg[mask]
        removed+=int(mask.sum())
        out.paste(Image.fromarray(src),(0,top))
    return out,removed

def target_size(w,h,s):
    if s.paper_size=="Originale": return w,h
    a,b=(n*MM_TO_PT for n in PAPER_MM[s.paper_size])
    landscape=s.format_orientation=="Orizzontale" or (s.format_orientation=="Auto" and w>h)
    return (b,a) if landscape else (a,b)

def fit_geometry(w,h,s):
    """Output width, height, and centered proportional content rectangle (pt)."""
    tw,th=target_size(w,h,s)
    if s.paper_size=="Originale": return tw,th,(0,0,w,h)
    margin=s.margin_mm*MM_TO_PT
    scale=min((tw-2*margin)/w,(th-2*margin)/h)
    fw,fh=w*scale,h*scale
    x=(tw-fw)/2; y=(th-fh)/2
    return tw,th,(x,y,x+fw,y+fh)

def formatted_preview(im,w,h,s,dpi):
    if s.paper_size=="Originale": return im
    tw,th,(x0,y0,x1,y1)=fit_geometry(w,h,s)
    scale=min(dpi/72,math.sqrt(1_800_000/(tw*th))*.995)
    ow,oh=max(1,round(tw*scale)),max(1,round(th*scale))
    box=(round(x0*scale),round(y0*scale),round(x1*scale),round(y1*scale))
    # Preserve the physical aspect ratio with the same fit as export.
    content=im.convert("RGB").resize((max(1,box[2]-box[0]),max(1,box[3]-box[1])),Image.Resampling.LANCZOS)
    canvas=Image.new("RGB",(ow,oh),"white")
    canvas.paste(content,(box[0],box[1]))
    return canvas
