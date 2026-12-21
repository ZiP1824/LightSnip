"""Application appearance, including custom Qt controls."""
from pathlib import Path
import re
import sys
from PySide6.QtCore import Qt,QPoint,QRect,QRectF,QSize,QObject
from PySide6.QtGui import QColor,QGuiApplication,QPainter
from PySide6.QtWidgets import (QApplication,QComboBox,QFontComboBox,QStyledItemDelegate,QFrame,
    QListView,QVBoxLayout,QAbstractItemView,QStyle,QProxyStyle)
from shiboken6 import isValid

ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
THEME_KEY='system/theme'
SYSTEM_THEME='跟随系统'
THEMES={SYSTEM_THEME:Qt.ColorScheme.Unknown,'日间模式':Qt.ColorScheme.Light,'夜间模式':Qt.ColorScheme.Dark}


def is_dark():
    app=QApplication.instance()
    return bool(app and app.property('lightSnipDark'))


def theme_color(day,night):
    return night if is_dark() else day


def themed_style(widget,day,night):
    widget._appearance_styles=(day,night)
    widget.setStyleSheet(theme_color(day,night))


class Appearance(QObject):
    def __init__(self,app,mode):
        super().__init__(app)
        self.app=app
        self.hints=app.styleHints()
        self.hints.colorSchemeChanged.connect(self.refresh)
        self.set_mode(mode)

    def set_mode(self,mode):
        self.scheme=THEMES.get(mode,Qt.ColorScheme.Unknown)
        self.hints.setColorScheme(self.scheme)
        self.refresh()

    def refresh(self):
        effective=self.hints.colorScheme() if self.scheme==Qt.ColorScheme.Unknown else self.scheme
        dark=effective==Qt.ColorScheme.Dark
        if self.app.property('lightSnipDark')==dark:return
        self.app.setProperty('lightSnipDark',dark)
        self.app.setStyleSheet(DARK_STYLE if dark else LIGHT_STYLE)
        for widget in self.app.allWidgets():
            if not isValid(widget):continue
            styles=getattr(widget,'_appearance_styles',None)
            if styles is not None:widget.setStyleSheet(styles[dark])
            widget.update()


def apply_appearance(mode):
    app=QApplication.instance()
    if hasattr(app,'lightSnipAppearance'):
        app.lightSnipAppearance.set_mode(mode)
    else:
        app.lightSnipAppearance=Appearance(app,mode)


class TooltipStyle(QProxyStyle):
    """Give every icon the same deliberate hover delay, including repeat hovers."""
    def __init__(self):
        super().__init__('Fusion')

    def styleHint(self,hint,option=None,widget=None,returnData=None):
        if hint==QStyle.StyleHint.SH_ToolTip_WakeUpDelay:return 500
        if hint==QStyle.StyleHint.SH_ToolTip_FallAsleepDelay:return 0
        return super().styleHint(hint,option,widget,returnData)


class _OptionDelegate(QStyledItemDelegate):
    def sizeHint(self,option,index):
        self.initStyleOption(option,index)
        width=option.fontMetrics.horizontalAdvance(option.text)+24
        if not option.icon.isNull():width+=24
        return QSize(width,32)

    def paint(self,painter,option,index):
        self.initStyleOption(option,index)
        enabled=bool(index.flags()&Qt.ItemFlag.ItemIsEnabled)
        active=bool(option.state&(QStyle.StateFlag.State_Selected|QStyle.StateFlag.State_MouseOver))
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        if active and enabled:
            painter.setBrush(QColor(theme_color('#eaf2ff','#253c5c')))
            painter.drawRoundedRect(option.rect.adjusted(0,1,0,-1),5,5)
        text_rect=option.rect.adjusted(10,0,-10,0)
        if not option.icon.isNull():
            option.icon.paint(painter,QRect(text_rect.left(),text_rect.center().y()-8,16,16))
            text_rect.adjust(24,0,0,0)
        painter.setFont(option.font)
        color=theme_color('#a3afbf','#78869a') if not enabled else theme_color('#216fdb','#9dc7ff') if active else theme_color('#263449','#e3eaf5')
        painter.setPen(QColor(color))
        text=option.fontMetrics.elidedText(option.text,Qt.TextElideMode.ElideRight,text_rect.width())
        painter.drawText(text_rect,Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,text)
        painter.restore()


class _OptionList(QListView):
    def mouseMoveEvent(self,event):
        super().mouseMoveEvent(event)
        index=self.indexAt(event.position().toPoint())
        if index.isValid() and index.flags()&Qt.ItemFlag.ItemIsEnabled:self.setCurrentIndex(index)

    def keyPressEvent(self,event):
        if event.key() in [Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Space]:
            self.window().choose(self.currentIndex())
            event.accept()
        elif event.key()==Qt.Key.Key_Escape:
            self.window().hide()
            event.accept()
        else:super().keyPressEvent(event)


class _ComboPopup(QFrame):
    def __init__(self,combo):
        super().__init__(combo,Qt.WindowType.Popup|Qt.WindowType.FramelessWindowHint|Qt.WindowType.NoDropShadowWindowHint)
        self.combo=combo
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName('comboPopup')
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet('QFrame#comboPopup {background:transparent;border:0;padding:0;}')
        layout=QVBoxLayout(self)
        layout.setContentsMargins(4,4,4,4)
        layout.setSpacing(0)
        self.list=_OptionList(self)
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setMinimumSize(0,0)
        self.list.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setMouseTracking(True)
        self.list.setUniformItemSizes(True)
        self.list.setModel(combo.model())
        self.list.setItemDelegate(_OptionDelegate(self.list))
        self.list.setStyleSheet('QListView {background:transparent;border:0;padding:0;margin:0;outline:0;} QListView::item {background:transparent;border:0;padding:0;margin:0;}')
        self.list.viewport().setStyleSheet('background:transparent;border:0;')
        self.list.clicked.connect(self.choose)
        layout.addWidget(self.list)

    def paintEvent(self,event):
        with QPainter(self) as painter:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            painter.fillRect(self.rect(),Qt.GlobalColor.transparent)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QColor(theme_color('#dce3ed','#3b4860')))
            painter.setBrush(QColor(theme_color('white','#222b39')))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),8,8)

    def choose(self,index):
        if not index.isValid() or not index.flags()&Qt.ItemFlag.ItemIsEnabled:return
        row=index.row()
        self.hide()
        self.combo.setCurrentIndex(row)
        self.combo.activated.emit(row)
        self.combo.textActivated.emit(self.combo.itemText(row))

    def hideEvent(self,event):
        if isValid(self.combo):QComboBox.hidePopup(self.combo)
        super().hideEvent(event)


def _popup(combo):
    if not hasattr(combo,'_themed_popup') or not isValid(combo._themed_popup):combo._themed_popup=_ComboPopup(combo)
    return combo._themed_popup


def _show_popup(combo):
    if not combo.isEnabled() or not combo.count():return
    popup=_popup(combo)
    view=popup.list
    view.setModel(combo.model())
    view.setRootIndex(combo.rootModelIndex())
    view.setModelColumn(combo.modelColumn())
    anchor=QRect(combo.mapToGlobal(QPoint()),combo.size())
    screen=QGuiApplication.screenAt(anchor.center()) or combo.screen()
    available=screen.availableGeometry().adjusted(4,4,-4,-4)
    width=min(max(combo.width(),view.sizeHintForColumn(combo.modelColumn())+8),available.width())
    wanted=min(combo.count(),combo.maxVisibleItems())*32+8
    below=available.bottom()-anchor.bottom()-4
    above=anchor.top()-available.top()-4
    if wanted<=below or below>=above:
        height=min(wanted,max(40,below))
        y=anchor.bottom()+5
    else:
        height=min(wanted,max(40,above))
        y=anchor.top()-height-4
    height=min(height,available.height())
    x=max(available.left(),min(anchor.left(),available.right()-width+1))
    y=max(available.top(),min(y,available.bottom()-height+1))
    popup.setGeometry(x,y,width,height)
    index=combo.model().index(combo.currentIndex(),combo.modelColumn(),combo.rootModelIndex())
    view.setCurrentIndex(index)
    popup.show()
    view.scrollTo(index,QAbstractItemView.ScrollHint.EnsureVisible)
    view.setFocus(Qt.FocusReason.PopupFocusReason)


class ThemedComboBox(QComboBox):
    def view(self):return _popup(self).list
    def showPopup(self):_show_popup(self)
    def hidePopup(self):
        if hasattr(self,'_themed_popup') and isValid(self._themed_popup):self._themed_popup.hide()
        super().hidePopup()


class ThemedFontComboBox(QFontComboBox):
    def view(self):return _popup(self).list
    def showPopup(self):_show_popup(self)
    def hidePopup(self):
        if hasattr(self,'_themed_popup') and isValid(self._themed_popup):self._themed_popup.hide()
        super().hidePopup()


LIGHT_STYLE='''
QWidget {font-family:"Microsoft YaHei UI";font-size:13px;color:#263449;}
QMainWindow,QDialog,QWidget#home {background:#f4f6fa;}
QLabel {background:transparent;}
QLabel#muted {color:#7a879a;font-size:12px;}
QLabel#title {font-size:26px;font-weight:600;}
QWidget#settingsSidebar {background:white;border-right:1px solid #e8edf4;}
QListWidget {background:white;border:0;outline:0;padding:16px 8px 0;}
QListWidget::item {height:42px;padding:0 10px;border:0;border-radius:7px;color:#526176;}
QListWidget::item:hover {background:#eff5ff;color:#2675dc;}
QListWidget::item:selected {background:#3286ff;color:white;}
QListWidget#annotationTextList {border:1px solid #dce3ed;border-radius:6px;padding:4px;}
QListWidget#annotationTextList::item {padding:7px;}
QListWidget#annotationTextList::item:hover,QListWidget#annotationTextList::item:selected {background:#eaf2ff;color:#216fdb;}
QFrame#card {background:white;border:1px solid #e6ebf2;border-radius:11px;}
QFrame#translationCard {background:white;border:1px solid #dce3ed;border-radius:5px;}
QFrame#translationCard QLabel {font-size:14px;}
QFrame#translationCard QToolButton {padding:3px;border-radius:3px;}
QPushButton {background:white;border:1px solid #dce3ed;border-radius:7px;padding:7px 12px;min-height:18px;}
QPushButton:hover {background:#f0f6ff;border-color:#a8c9fa;color:#236ed0;}
QPushButton:pressed {background:#e4efff;border-color:#80b1fa;}
QPushButton:focus {border-color:#85b4fa;}
QPushButton#primary {background:#3286ff;color:white;border:1px solid #3286ff;}
QPushButton#primary:hover {background:#2479f1;border-color:#2479f1;}
QPushButton#primary:pressed {background:#1869d9;border-color:#1869d9;}
QPushButton:disabled {background:#f5f7fa;color:#aab4c3;border-color:#e6ebf2;}
QToolBar {background:white;spacing:4px;border:0;padding:5px;}
QToolButton {background:transparent;padding:5px;color:#28364b;border:0;border-radius:5px;}
QToolButton:hover {background:#edf4ff;}
QToolButton:checked {background:#dfecff;color:#2474df;}
QTextEdit,QPlainTextEdit,QLineEdit,QKeySequenceEdit,QComboBox,QSpinBox,QDoubleSpinBox {
 background:white;border:1px solid #dce3ed;border-radius:7px;selection-background-color:#dceaff;selection-color:#234d8b;
}
QLineEdit,QKeySequenceEdit {padding:6px 10px;min-height:20px;}
QLineEdit:hover,QKeySequenceEdit:hover,QComboBox:hover,QSpinBox:hover,QDoubleSpinBox:hover {border-color:#b7c9df;}
QLineEdit:focus,QKeySequenceEdit:focus,QTextEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus {border-color:#78aef9;}
QLineEdit:disabled,QComboBox:disabled,QSpinBox:disabled {background:#f5f7fa;color:#a3afbf;}
QKeySequenceEdit {border:0;background:transparent;padding:0;min-height:34px;}
QKeySequenceEdit QLineEdit {border:1px solid #dce3ed;background:#f8fafd;border-radius:7px;padding:6px 10px;min-height:20px;}
QTextEdit,QPlainTextEdit {padding:10px;}
QPlainTextEdit#ocrText {border-radius:6px;padding:12px;font-size:14px;}
QComboBox {background:#f8fafd;padding:5px 30px 5px 10px;min-height:20px;min-width:96px;}
QComboBox::drop-down {subcontrol-origin:border;subcontrol-position:top right;width:28px;border:0;background:transparent;}
QComboBox::down-arrow {image:url("$DOWN");width:12px;height:12px;}
QComboBox QAbstractItemView {background:white;border:0;padding:0;outline:0;selection-background-color:#eaf2ff;selection-color:#216fdb;}
QComboBox QAbstractItemView::item {padding:6px 10px;min-height:20px;border:0;border-radius:4px;}
QComboBox QAbstractItemView::item:selected {background:#eaf2ff;color:#216fdb;}
QSpinBox,QDoubleSpinBox {background:#f8fafd;padding:5px 30px 5px 10px;min-height:20px;}
QSpinBox::up-button,QDoubleSpinBox::up-button {subcontrol-origin:border;subcontrol-position:top right;width:24px;height:16px;border:0;border-left:1px solid #e3e9f2;border-top-right-radius:7px;background:transparent;}
QSpinBox::down-button,QDoubleSpinBox::down-button {subcontrol-origin:border;subcontrol-position:bottom right;width:24px;height:16px;border:0;border-left:1px solid #e3e9f2;border-bottom-right-radius:7px;background:transparent;}
QSpinBox::up-button:hover,QSpinBox::down-button:hover,QDoubleSpinBox::up-button:hover,QDoubleSpinBox::down-button:hover {background:#e7f0ff;}
QSpinBox::up-arrow,QDoubleSpinBox::up-arrow {image:url("$UP");width:12px;height:12px;}
QSpinBox::down-arrow,QDoubleSpinBox::down-arrow {image:url("$DOWN");width:12px;height:12px;}
QCheckBox {spacing:10px;min-height:22px;background:transparent;}
QCheckBox::indicator {width:18px;height:18px;border:1px solid #cdd7e5;border-radius:4px;background:white;}
QCheckBox::indicator:hover {border-color:#78aef9;background:#f6faff;}
QCheckBox::indicator:checked {border-color:#3286ff;background:#3286ff;image:url("$CHECK");}
QCheckBox::indicator:disabled {border-color:#e1e7ef;background:#f1f4f8;}
QSlider::groove:horizontal {height:4px;border:0;background:#e1e8f2;border-radius:2px;}
QSlider::sub-page:horizontal {background:#3286ff;border-radius:2px;}
QSlider::handle:horizontal {background:white;border:2px solid #3286ff;width:11px;margin:-5px 0;border-radius:7px;}
QScrollArea {border:0;background:transparent;}
QScrollBar:vertical {background:transparent;width:8px;margin:3px 0;}
QScrollBar::handle:vertical {background:#cdd7e5;border-radius:4px;min-height:28px;}
QScrollBar::handle:vertical:hover {background:#aabbd1;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;border:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QScrollBar:horizontal {background:transparent;height:8px;margin:0 3px;}
QScrollBar::handle:horizontal {background:#cdd7e5;border-radius:4px;min-width:28px;}
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {width:0;border:0;}
QScrollBar::add-page:horizontal,QScrollBar::sub-page:horizontal {background:transparent;}
QMenu {background:white;border:1px solid #dce3ed;border-radius:7px;padding:5px;}
QMenu::item {padding:7px 22px;border-radius:4px;}
QMenu::item:selected {background:#eaf2ff;color:#216fdb;}
QMenu::separator {height:1px;background:#e8edf4;margin:5px 7px;}
QStatusBar {color:#7a879a;background:#f4f6fa;border:0;}
QToolTip {background:white;color:#263449;border:1px solid #cdd7e5;border-radius:5px;padding:6px 8px;font-size:12px;}
QSplitter::handle {background:#e6ebf2;}
'''.replace('$DOWN',(ROOT/'assets/ui/chevron-down.svg').as_posix()).replace('$UP',(ROOT/'assets/ui/chevron-up.svg').as_posix()).replace('$CHECK',(ROOT/'assets/ui/check-white.svg').as_posix())

# Reuse the control geometry and states. Only the application palette changes.
_NIGHT_COLORS={
    'white':'#222b39',
    '#263449':'#e3eaf5', '#28364b':'#e3eaf5', '#526176':'#b8c6d9',
    '#7a879a':'#a7b6cb', '#a3afbf':'#8796ab', '#aab4c3':'#8796ab',
    '#f4f6fa':'#181e28', '#f5f7fa':'#202736', '#f8fafd':'#1b2432',
    '#e8edf4':'#303b4e', '#e6ebf2':'#343f52', '#dce3ed':'#3b4860',
    '#e3e9f2':'#3b4860', '#e1e7ef':'#354054', '#e1e8f2':'#354054',
    '#cdd7e5':'#52627b', '#f1f4f8':'#283243', '#aabbd1':'#6b7d97',
    '#eff5ff':'#273a54', '#f0f6ff':'#2a3d59', '#e4efff':'#304866',
    '#edf4ff':'#273a54', '#dfecff':'#304866', '#eaf2ff':'#253c5c',
    '#dceaff':'#35547d', '#e7f0ff':'#2d4567', '#f6faff':'#283c58',
    '#2675dc':'#a9ccff', '#236ed0':'#a9ccff', '#2474df':'#a9ccff',
    '#216fdb':'#9dc7ff', '#234d8b':'#f2f6ff',
    '#a8c9fa':'#536f94', '#80b1fa':'#6489b9', '#85b4fa':'#6489b9',
    '#b7c9df':'#596c87', '#78aef9':'#81adf0',
    '#3286ff':'#2665c7', '#2479f1':'#2d70d5', '#1869d9':'#2459af',
}


def _night_declaration(match):
    prop,value=match.groups()
    if prop=='color' and value=='white':value='#f2f6ff'
    elif prop=='background' and value=='#263449':value='#303d51'
    elif 'url(' not in value:
        value=re.sub(r'#[0-9a-f]{6}\b|\bwhite\b',
                     lambda color:_NIGHT_COLORS.get(color[0],color[0]),value)
    return f'{prop}:{value}'


DARK_STYLE=re.sub(r'([a-z-]+):([^;{}]+)(?=;|})',_night_declaration,LIGHT_STYLE)
DARK_STYLE=DARK_STYLE.replace('/chevron-down.svg','/chevron-down-dark.svg').replace('/chevron-up.svg','/chevron-up-dark.svg')
