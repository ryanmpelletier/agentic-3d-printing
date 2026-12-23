import trimesh, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
S=[(29.0,-30.0),(-39.7,-12.8),(4.6,41.5)]
fig,axs=plt.subplots(2,4,figsize=(16,8.4),dpi=100); fig.patch.set_facecolor("#18181a")
for row,v in enumerate(("v11","v12")):
    b=trimesh.load(f"/exports/designs/.dev/{v}/afus_base.stl")
    sec=b.section(plane_origin=[0,0,16.0],plane_normal=[0,0,1])
    for i,(x,y) in enumerate(S):
        ax=axs[row,i]; ax.set_facecolor("#18181a")
        for L in sec.discrete:
            if np.min(np.hypot(L[:,0]-x,L[:,1]-y))<7: ax.plot(L[:,0],L[:,1],color="#e0e0e0",lw=1.2)
        hole=[L for L in sec.discrete if np.max(np.hypot(L[:,0]-x,L[:,1]-y))<1.6]
        t=f"{v} {'ABC'[i]}"
        if hole:
            r=np.hypot(hole[0][:,0]-x,hole[0][:,1]-y); t+=f": hole r {r.mean():.2f} ±{r.std():.3f}"
        ax.set_title(t,color="w",fontsize=11)
        ax.set_xlim(x-6,x+6); ax.set_ylim(y-6,y+6); ax.set_aspect("equal"); ax.axis("off")
    x,y=S[1]; q2=b.section(plane_origin=[x,y,0],plane_normal=[1,0,0])
    ax=axs[row,3]; ax.set_facecolor("#18181a")
    for L in q2.discrete:
        m=(np.abs(L[:,1]-y)<8)&(L[:,2]<30)
        if m.sum()>1: ax.plot(np.where(m,L[:,1],np.nan),np.where(m,L[:,2],np.nan),color="#e0e0e0",lw=1.0)
    ax.set_xlim(y-8,y+8); ax.set_ylim(6,28); ax.set_aspect("equal"); ax.axis("off"); ax.set_title(f"{v} B: side cut (hole from below)",color="w",fontsize=11)
fig.suptitle("screw bosses at z 16: v11 (voxel) vs v12 (exact cylinders + cone tip)",color="w")
fig.savefig("/exports/designs/.dev/v12/screw_holes.png",facecolor=fig.get_facecolor(),bbox_inches="tight")
