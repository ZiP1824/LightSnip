"""Timestamped export names and exclusive creation for automatic screenshots."""
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from threading import Lock
from PySide6.QtCore import QObject,Signal,QCoreApplication

_lock=Lock()
_recent_sequences=OrderedDict()
_location_events=None


class SaveLocationEvents(QObject):
    changed=Signal(str)


def save_location_events():
    global _location_events
    if _location_events is None:_location_events=SaveLocationEvents(QCoreApplication.instance())
    return _location_events


def default_save_directory():
    from PySide6.QtCore import QStandardPaths
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation) or str(Path.home()))


def save_directory():
    from settings_ui import preferences
    value=str(preferences().value('save/path','')).strip()
    return Path(value).expanduser().resolve() if value else default_save_directory()


def choose_save_path(parent,title,prefix='qingjie'):
    from PySide6.QtWidgets import QFileDialog
    directory=save_directory()
    # A removed/unavailable folder falls back to the nearest existing parent.
    while not directory.is_dir() and directory.parent!=directory:directory=directory.parent
    suggested=directory/capture_filename(prefix,directory=directory)
    path,_=QFileDialog.getSaveFileName(parent,title,str(suggested),'PNG 图片 (*.png)')
    return path


def remember_saved_file(path):
    set_save_directory(Path(path).expanduser().resolve().parent)


def set_save_directory(directory):
    from settings_ui import preferences
    directory=str(Path(directory).expanduser().resolve())
    cfg=preferences()
    cfg.setValue('save/path',directory)
    cfg.sync()
    save_location_events().changed.emit(directory)


def capture_filename(prefix='qingjie',extension='.png',directory=None):
    stem=f'{prefix}-{datetime.now():%Y%m%d-%H%M%S}'
    if directory is not None:
        folder=Path(directory)
        name=stem+extension
        sequence=2
        while (folder/name).exists():
            name=f'{stem}-{sequence}{extension}'
            sequence+=1
        return name

    # Callers without a destination cannot check files on disk.
    key=(stem,extension)
    with _lock:
        sequence=_recent_sequences.pop(key,0)+1
        _recent_sequences[key]=sequence
        if len(_recent_sequences)>256:_recent_sequences.popitem(last=False)
    return (stem if sequence==1 else f'{stem}-{sequence}')+extension


def save_new_png(pixmap,directory,prefix='qingjie'):
    from PySide6.QtCore import QBuffer,QIODevice
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    buffer=QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not pixmap.save(buffer,'PNG'):raise OSError('无法编码截图图片。')
    payload=bytes(buffer.data())
    while True:
        path=directory/capture_filename(prefix,directory=directory)
        try:
            with path.open('xb') as stream:stream.write(payload)
            return path
        except FileExistsError:
            # Another process can create the same name after the existence
            # check. Exclusive creation ensures its screenshot stays intact.
            continue
