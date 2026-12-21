from pathlib import Path
import sys
from PySide6.QtCore import Qt,QSize,QByteArray
from PySide6.QtGui import QIcon,QIconEngine,QPixmap,QPainter,QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QToolBar,QToolButton
from theme import is_dark

ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))


class IconToolBar(QToolBar):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        extension=self.findChild(QToolButton,'qt_toolbar_ext_button')
        if extension is not None:extension.setToolTip('更多工具')


class AppearanceIcon(QIconEngine):
    def __init__(self,day,night):
        super().__init__()
        self.day=day
        self.night=night

    def clone(self):
        return AppearanceIcon(self.day,self.night)

    def current_icon(self):
        return self.night if is_dark() else self.day

    def paint(self,painter,rect,mode,state):
        self.current_icon().paint(painter,rect,Qt.AlignmentFlag.AlignCenter,mode,state)

    def pixmap(self,size,mode,state):
        return self.current_icon().pixmap(size,mode,state)

    def scaledPixmap(self,size,mode,state,scale):
        return self.current_icon().pixmap(size,scale,mode,state)


def monochrome_icon(pixmap):
    night=QPixmap(pixmap)
    with QPainter(night) as painter:
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(night.rect(),QColor('#e3eaf5'))
    return QIcon(AppearanceIcon(QIcon(pixmap),QIcon(night)))


def lucide(name,color=None,size=20,*,dark_color=None):
    svg=(ROOT/'assets'/'lucide'/(name+'.svg')).read_text(encoding='utf-8')
    if color is None:
        color='#000000'
        dark_color='#e3eaf5'
    day=render_icon(svg,color,size)
    if dark_color is None:return day
    return QIcon(AppearanceIcon(day,render_icon(svg,dark_color,size)))


def render_icon(svg,color,size):
    svg=svg.replace('currentColor',color).replace('stroke-width="2"','stroke-width="1.8"')
    renderer=QSvgRenderer(QByteArray(svg.encode()))
    icon=QIcon()
    for ratio in [1,2,3]:
        pix=QPixmap(size*ratio,size*ratio)
        pix.fill(Qt.GlobalColor.transparent)
        p=QPainter(pix)
        renderer.render(p)
        p.end()
        pix.setDevicePixelRatio(ratio)
        icon.addPixmap(pix)
    return icon


TOOLBAR_STYLE='''
QToolBar {background:#fafafa;border:1px solid #d5d8de;border-radius:7px;padding:3px;spacing:1px;}
QToolButton {background:transparent;border:0;border-radius:4px;padding:5px;color:#343a40;}
QToolButton:hover {background:#e8edf3;} QToolButton:checked {background:#deebfc;}
QToolButton::menu-indicator {image:none;width:0;}
QToolBar::separator {background:#dfe2e6;width:1px;margin:6px 5px;}
QLabel {color:#53657b;font-size:12px;background:transparent;border:0;}
QComboBox {background:#eff1f4;border:0;border-radius:4px;padding:2px 7px;min-height:20px;}
'''

DARK_TOOLBAR_STYLE='''
QToolBar {background:#222b39;border:1px solid #3b4860;border-radius:7px;padding:3px;spacing:1px;}
QToolButton {background:transparent;border:0;border-radius:4px;padding:5px;color:#e3eaf5;}
QToolButton:hover {background:#2b3b50;} QToolButton:checked {background:#304866;}
QToolButton::menu-indicator {image:none;width:0;}
QToolBar::separator {background:#3b4860;width:1px;margin:6px 5px;}
QLabel {color:#b8c6d9;font-size:12px;background:transparent;border:0;}
QComboBox {background:#303d51;border:0;border-radius:4px;padding:2px 7px;min-height:20px;}
'''
