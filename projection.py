import cv2 as cv
import numpy as np
from math import log,exp
S=.38
def scale(y):return (y+310)*.001
def screen(x,y):return round(370+x*scale(y))
def norm(x,y):return (x-370)/scale(y)
def iy(y):return round(S*1111*log((y+430)/505))
def py(y):return 505*exp(y/(S*1111))-430
def ix(x,y):return round(S*norm(x,y)+106)
Y,X=np.indices((iy(840),212),np.float32)
Y=505*np.exp(Y/(S*1111))-430
X=370+(X-106)*scale(Y)/S
maps=cv.convertMaps(X,Y,cv.CV_16SC2)
def warp(f):
 return cv.remap(f,*maps,cv.INTER_LINEAR)
