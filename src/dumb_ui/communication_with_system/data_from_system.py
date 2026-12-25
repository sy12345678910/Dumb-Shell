from abc import ABCMeta, abstractmethod

from PySide6.QtCore import QObject, Signal


class QABCMeta(type(QObject), ABCMeta):
    pass

class GetDataFromSystem(QObject, metaclass=QABCMeta):
    valueChanged = Signal(int)

    @abstractmethod
    def get_data(self) -> int:
        pass

    @abstractmethod
    def set_data(self, value: int) -> None:
        pass
