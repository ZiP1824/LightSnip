import ctypes
from ctypes.wintypes import POINT,HWND
from PySide6.QtCore import Qt,QRect,QPoint
from PySide6.QtGui import QPixmap,QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QWidget,QToolTip,QSlider
from app import Pin,TooltipStyle,apply_appearance
from types import SimpleNamespace
app=QApplication([])
app.setStyle(TooltipStyle())
apply_appearance('日间模式')
user=ctypes.windll.user32
user.WindowFromPoint.restype=HWND
user.WindowFromPoint.argtypes=[POINT]
user.GetWindowLongW.argtypes=[HWND,ctypes.c_int]
back=QWidget(None,Qt.WindowType.FramelessWindowHint)
back.setGeometry(150,150,360,200)
back.show()
back.raise_()
QTest.qWait(200)
pix=QPixmap(360,200)
pix.fill(QColor('#85c9d0'))
pin=Pin(pix,SimpleNamespace(hotkeys=SimpleNamespace(current={9:'Ctrl+Shift+5'})),QRect(150,150,360,200))
def window_at(hwnd):
    point=POINT(120,100)
    user.ClientToScreen(HWND(hwnd),ctypes.byref(point))
    return user.WindowFromPoint(point)

below=window_at(int(back.winId()))
def enable_and_check():
    global below
    pin.hide()
    QTest.qWait(100)
    below=window_at(int(back.winId()))
    assert below and below!=int(pin.winId())
    pin.set_passthrough(True)
    pin.show()
    check(True)

def check(through,top=True):
    QTest.qWait(90)
    hwnd=int(pin.winId())
    style=user.GetWindowLongW(hwnd,-20)
    hit=window_at(int(back.winId()))
    print('native style',hex(style),'hit',hit,'pin',hwnd,'expected underlying',below,pin.geometry(),pin.windowOpacity(),flush=True)
    assert bool(style & 8)==top
    assert hit==(below if through else hwnd)
    assert pin.image_rect().translated(pin.pos())==back.geometry()
    assert abs(pin.windowOpacity()-pin.opacity/100)<.01
pin.set_opacity(100)
check(False)
pin.toggle_top()
check(False,False)
pin.toggle_top()
enable_and_check()
pin.set_passthrough(False)
check(False)
pin.set_opacity(65)
check(False)
pin.toggle_top()
check(False,False)
pin.toggle_top()
check(False)
enable_and_check()
pin.set_passthrough(False)
check(False)
for mode in ['日间模式','夜间模式']:
    apply_appearance(mode)
    pin.set_hover(True)
    QToolTip.showText(pin.mapToGlobal(QPoint(50,50)),mode,pin.top_button)
    QTest.qWait(180)
    tip=next(w for w in app.topLevelWidgets() if w.isVisible() and w.windowType()==Qt.WindowType.ToolTip)
    grab=tip.grab().toImage()
    color=grab.pixelColor(6,6)
    print(mode,color.name(),flush=True)
    assert (color.lightness()>150)==(mode=='日间模式')
    QToolTip.hideText()
    QTest.qWait(350)
menu=pin.pin_menu()
menu.popup(QPoint(190,200))
QTest.qWait(100)
menu.grab().save('pin-preview-v48.png')
slider=menu.findChildren(QSlider)[0]
QTest.mouseClick(slider,Qt.MouseButton.LeftButton,pos=QPoint(8,slider.height()//2))
assert pin.opacity!=65 and menu.isVisible()
menu.close()
pin.close()
back.close()
print('OK')
