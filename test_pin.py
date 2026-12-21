import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace
from PySide6.QtCore import Qt,QPoint,QRect,QEvent
from PySide6.QtGui import QPixmap,QColor,QWheelEvent
from PySide6.QtWidgets import QApplication,QSlider
from PySide6.QtTest import QTest
from app import Pin,Overlay,Home

app=QApplication.instance() or QApplication([])
left=Qt.MouseButton.LeftButton


class PinChecks(unittest.TestCase):
    def setUp(self):
        self.pix=QPixmap(800,400)
        self.pix.fill(QColor('#fab123'))
        self.box=QRect(120,90,320,160)
        self.home=SimpleNamespace(pins=[],clear_overlays=Mock())
        self.home.pin=lambda *args:Home.pin(self.home,*args)
        flags=patch('app.flag',side_effect=lambda name,default=False:default)
        flags.start()
        self.addCleanup(flags.stop)

    def tearDown(self):
        Home.close_pins(self.home)
        app.sendPostedEvents(None,QEvent.Type.DeferredDelete)

    def create(self):
        self.home.pin(self.pix,self.box)
        app.processEvents()
        return self.home.pins[-1]

    def test_toolbar_and_keyboard_keep_annotation_and_screen_geometry(self):
        screen=app.primaryScreen()
        frozen=QPixmap(screen.size())
        frozen.fill(Qt.GlobalColor.white)
        overlay=Overlay(screen,frozen,self.home)
        try:
            overlay.set_selection(self.box)
            overlay.canvas.begin_text(QPoint(20,20))
            overlay.canvas.text_editor.setPlainText('test')
            overlay.canvas.commit_text()
            expected=overlay.canvas.pixmap().toImage()
            action=next(a for a in overlay.bar.actions() if 'Ctrl+T' in a.text())
            self.assertFalse(action.icon().isNull())
            action.trigger()
            other=Overlay(screen,frozen,self.home)
            self.home.overlays=[overlay,other]
            self.home.current_capture=overlay
            QTest.keyClick(other,Qt.Key.Key_T,Qt.KeyboardModifier.ControlModifier)
            other.close()
            other.deleteLater()
            self.assertEqual(self.home.clear_overlays.call_count,2)
            self.assertEqual(len(self.home.pins),2)
            for pin in self.home.pins:
                self.assertEqual(pin.image_rect().translated(pin.pos()),self.box.translated(screen.geometry().topLeft()))
                self.assertEqual(pin.original.toImage(),expected)
        finally:
            overlay.close()
            overlay.deleteLater()

    def test_menu_zoom_opacity_top_and_original(self):
        pin=self.create()
        menu=pin.pin_menu()
        opacity,zoom=menu.findChildren(QSlider)
        opacity.setValue(55)
        zoom.setValue(150)
        self.assertAlmostEqual(pin.windowOpacity(),.55,delta=.005)
        self.assertEqual(pin.image_rect().size(),self.box.size()*1.5)
        rect=pin.geometry()
        menu.actions()[0].trigger()
        self.assertFalse(pin.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        self.assertEqual(pin.geometry(),rect)
        pin.top_button.click()
        self.assertTrue(pin.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        pin.original_size()
        self.assertEqual(pin.image_rect().size(),self.box.size())
        self.assertEqual(pin.original.toImage(),self.pix.toImage())

    def test_hidden_unlock_and_close_all(self):
        a,b=self.create(),self.create()
        a.set_passthrough(True)
        self.assertTrue(a.windowFlags() & Qt.WindowType.WindowTransparentForInput)
        self.assertFalse(b.passthrough)
        Home.toggle_pins(self.home)
        Home.unlock_pins(self.home)
        self.assertFalse(a.isVisible())
        Home.toggle_pins(self.home)
        self.assertTrue(a.isVisible())
        self.assertFalse(a.windowFlags() & Qt.WindowType.WindowTransparentForInput)
        Home.close_pins(self.home)
        self.assertEqual(self.home.pins,[])
        self.assertEqual(self.home.last_pin.toImage(),self.pix.toImage())

    def test_drag_all_corners_and_body(self):
        pin=self.create()
        for x,y in [(1,1),(318,1),(1,158),(318,158),(75,80)]:
            margin=pin.SHADOW_MARGIN
            pin.setGeometry(self.box.adjusted(-margin,-margin,margin,margin))
            p=pin.image_rect().topLeft()+QPoint(x,y)
            d=QPoint(-32 if x==1 else 32,-16 if y==1 else 16)
            QTest.mousePress(pin,left,pos=p)
            QTest.mouseMove(pin,p+d)
            QTest.mouseRelease(pin,left,pos=p)
            if x==75:
                self.assertEqual(pin.image_rect().translated(pin.pos()),self.box.translated(d))
            else:
                self.assertEqual(pin.image_rect().translated(pin.pos()),self.box.adjusted(min(0,d.x()),min(0,d.y()),max(0,d.x()),max(0,d.y())))

    def test_wheel_and_hover(self):
        pin=self.create()
        pin.set_hover(True)
        self.assertTrue(pin.close_button.isVisible())
        pin.set_hover(False)
        self.assertFalse(pin.top_button.isVisible())
        pin.set_opacity(70)
        for mod in [Qt.KeyboardModifier.ControlModifier,Qt.KeyboardModifier.NoModifier]:
            p=pin.image_rect().topLeft()+QPoint(40,20)
            global_point=pin.mapToGlobal(p)
            e=QWheelEvent(p,global_point,QPoint(),QPoint(0,120),Qt.MouseButton.NoButton,mod,Qt.ScrollPhase.NoScrollPhase,False)
            app.sendEvent(pin,e)
        self.assertEqual(pin.opacity,75)
        self.assertEqual(pin.image_rect().size(),self.box.size()*1.1)
        self.assertEqual(pin.mapToGlobal(pin.image_rect().topLeft()+QPoint(44,22)),global_point)

    def test_border_and_shadow_stay_visible_without_hover(self):
        pin=self.create()
        pin.set_opacity(100)
        pin.set_hover(False)
        for passthrough in (False,True):
            pin.set_passthrough(passthrough)
            app.processEvents()
            grab=pin.grab()
            pixels=grab.toImage()
            rect=pin.image_rect()
            scale=grab.devicePixelRatio()
            def color(x,y):
                return pixels.pixelColor(round(x*scale),round(y*scale))
            x=rect.center().x()
            self.assertEqual(color(x,rect.top()).name(),'#76a4df')
            self.assertEqual(color(x,rect.top()+2).name(),'#fab123')
            self.assertGreater(color(x,rect.bottom()+1).alpha(),
                               color(x,rect.bottom()+6).alpha())
            self.assertGreater(color(x,rect.bottom()+6).alpha(),0)
            self.assertFalse(pin.close_button.isVisible())
