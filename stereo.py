"""Calibrate fixed parallel cameras and save a stereo disparity image. Python OpenCV + numpy."""
import argparse
from pathlib import Path
import cv2 as cv
import numpy as np


def frames(folder):
    left,right=(cv.imread(str(folder/(s+".jpg")),cv.IMREAD_GRAYSCALE) for s in ("left","right"))
    if left is None or right is None or left.shape!=right.shape:
        raise ValueError("Need left.jpg and right.jpg at identical resolution in "+str(folder))
    return left,right


def calibrate(a):
    if a.square_mm<=0 or min(a.cols,a.rows)<3:
        raise ValueError("Specify the inner corners and measured square size.")
    points=np.zeros((a.cols*a.rows,3),np.float32)
    points[:,:2]=np.mgrid[0:a.cols,0:a.rows].T.reshape(-1,2)*a.square_mm
    objects=[];ls=[];rs=[];size=None
    for folder in sorted(a.folder.iterdir()):
        if not folder.is_dir():continue
        left,right=frames(folder);frame_size=left.shape[::-1]
        if size and frame_size!=size:raise ValueError("Mixed capture resolution.")
        size=frame_size
        found=[cv.findChessboardCornersSB(im,(a.cols,a.rows)) for im in (left,right)]
        if all(ok for ok,_ in found):
            objects.append(points.copy());ls.append(found[0][1]);rs.append(found[1][1])
    if len(objects)<10:raise ValueError("Need at least ten complete pairs showing the stationary board at varied angles.")
    _,kl,dl,_,_=cv.calibrateCamera(objects,ls,size,None,None)
    _,kr,dr,_,_=cv.calibrateCamera(objects,rs,size,None,None)
    err,kl,dl,kr,dr,R,T,_,_=cv.stereoCalibrate(objects,ls,rs,kl,dl,kr,dr,size,flags=cv.CALIB_FIX_INTRINSIC)
    if not np.isfinite(err) or err>1.0:raise ValueError("Reprojection RMS exceeds 1 pixel. Check lens order, focus and calibration pairs.")
    if abs(T[0,0])<abs(T[1,0]) or T[0,0]>=0:raise ValueError("Check left/right camera order and horizontal alignment.")
    r1,r2,p1,p2,Q,_,_=cv.stereoRectify(kl,dl,kr,dr,size,R,T,alpha=0)
    maps=[*cv.initUndistortRectifyMap(kl,dl,r1,p1,size,cv.CV_32FC1),*cv.initUndistortRectifyMap(kr,dr,r2,p2,size,cv.CV_32FC1)]
    with a.output.open("xb") as f:
        np.savez_compressed(f,lx=maps[0],ly=maps[1],rx=maps[2],ry=maps[3],size=size,Q=Q)
    print("Used %d pairs. RMS %.2f px. Measured baseline %.1f mm."%(len(objects),err,np.linalg.norm(T)))


def disparity(a):
    left,right=frames(a.folder)
    with np.load(a.calibration,allow_pickle=False) as cal:
        if tuple(cal["size"])!=left.shape[::-1]:raise ValueError("Use the calibration resolution.")
        l=cv.remap(left,cal["lx"],cal["ly"],cv.INTER_LINEAR)
        r=cv.remap(right,cal["rx"],cal["ry"],cv.INTER_LINEAR)
        matcher=cv.StereoSGBM_create(minDisparity=0,numDisparities=64,blockSize=5,P1=200,P2=800,
            uniquenessRatio=12,speckleWindowSize=75,speckleRange=2,disp12MaxDiff=1)
        d=matcher.compute(l,r).astype(np.float32)/16
    good=d>0
    if not good.any():raise ValueError("Insufficient texture or overlap to estimate disparity.")
    heat=cv.applyColorMap(np.uint8(np.clip(d,0,64)*255/64),cv.COLORMAP_VIRIDIS);heat[~good]=0
    ok,encoded=cv.imencode(".png",heat)
    if not ok:raise RuntimeError("PNG encode failed")
    with a.output.open("xb") as f:f.write(encoded)
    print("Saved relative disparity. Black pixels have no accepted match.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    c=sub.add_parser("calibrate");c.add_argument("folder",type=Path);c.add_argument("output",type=Path)
    c.add_argument("--cols",type=int,default=9);c.add_argument("--rows",type=int,default=6);c.add_argument("--square-mm",type=float,required=True)
    d=sub.add_parser("disparity");d.add_argument("folder",type=Path);d.add_argument("calibration",type=Path);d.add_argument("output",type=Path)
    args=p.parse_args();(calibrate if args.cmd=="calibrate" else disparity)(args)
