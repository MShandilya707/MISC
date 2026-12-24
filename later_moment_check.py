import json, sys, numpy as np
sys.path.insert(0, ".")
import failure_predictor as fp
from pathlib import Path
rows=[]
for n in ("collect_nudge","collect_clean"):
    d=Path("runs/runs")/n
    for c in json.loads((d/"report.json").read_text())["cases"]:
        cd=d/"task_{:02d}_init_{:03d}".format(c["task_id"],c["init_state_id"])
        t=np.load(cd/"trunk.npz"); b=np.load(cd/"continue.npz")
        assert np.allclose(t["states"][1:,8:10],t["robot0_gripper_qpos"],atol=2e-2), "joint layout differs"
        states=np.vstack([t["states"],b["states"][1:]]); actions=np.vstack([t["actions"],b["actions"]])
        rows.append((n,c["task_id"],c["init_state_id"],c["decision_step"],states[:,1:10],actions,c["branches"]["continue"]["success"]))
for k in (0,20,40,60,80):
    use=[r for r in rows if len(r[5])>=r[3]+k and not (r[6] and len(r[5])==r[3]+k)]
    x=[]
    for n,task,init,dec,q,a,ok in use:
        i=dec+k; width=np.abs(q[:i+1,7]-q[:i+1,8])
        x.append(np.concatenate([np.eye(10)[task],q[i],[width[-1]],q[i]-q[i-10],q[i]-q[i-20],
                 a[i-10:i].mean(0),a[i-10:i].std(0),a[i-30:i].mean(0),[width[i-30:].min(),width[i-30:].max()]]))
    x=np.stack(x); y=np.array([not r[6] for r in use],float); g=np.array([r[2] for r in use]); f=fp.group_folds(g)
    task=np.eye(10)[[r[1] for r in use]]; nud=np.array([r[0]=="collect_nudge" for r in use])
    out=[]
    for feats in (task,x):
        risk=fp.crossfit(feats,y,g,f); out+= [fp.auroc(y,risk), fp.auroc(y[nud],risk[nud])]
    print("+%d steps: still running %d, failures %d | task only all %.2f nudge %.2f | readings all %.2f nudge %.2f"%(k,len(use),y.sum(),*out))
