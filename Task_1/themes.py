DARK_QSS = """
QMainWindow {
    background-color: #18181b;
    color: #f4f4f5;
}
QMenuBar {
    background-color: #27272a;
    color: #f4f4f5;
    border-bottom: 1px solid #3f3f46;
}
QMenuBar::item:selected {
    background-color: #3f3f46;
}
QMenu {
    background-color: #27272a;
    color: #f4f4f5;
    border: 1px solid #3f3f46;
}
QMenu::item:selected {
    background-color: #059669;
}
QDockWidget {
    color: #f4f4f5;
    titlebar-close-icon: none;
}
QDockWidget::title {
    background-color: #27272a;
    padding: 6px;
    border-bottom: 1px solid #3f3f46;
}
QListWidget {
    background-color: #1f1f23;
    color: #e4e4e7;
    border: none;
    outline: none;
}
QListWidget::item {
    padding: 6px 10px;
}
QListWidget::item:selected {
    background-color: #065f46;
    color: #ecfdf5;
}
QTabWidget::pane {
    border: 1px solid #3f3f46;
    background-color: #18181b;
}
QTabBar::tab {
    background-color: #27272a;
    color: #a1a1aa;
    padding: 7px 14px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background-color: #18181b;
    color: #f4f4f5;
}
"""

LIGHT_QSS = """
QMainWindow {
    background-color: #f4f4f5;
    color: #18181b;
}
QMenuBar {
    background-color: #e4e4e7;
    color: #18181b;
    border-bottom: 1px solid #d4d4d8;
}
QMenuBar::item:selected {
    background-color: #d4d4d8;
}
QMenu {
    background-color: #ffffff;
    color: #18181b;
    border: 1px solid #d4d4d8;
}
QMenu::item:selected {
    background-color: #d1fae5;
    color: #064e3b;
}
QDockWidget {
    color: #18181b;
}
QDockWidget::title {
    background-color: #e4e4e7;
    padding: 6px;
    border-bottom: 1px solid #d4d4d8;
}
QListWidget {
    background-color: #fafafa;
    color: #18181b;
    border: none;
    outline: none;
}
QListWidget::item {
    padding: 6px 10px;
}
QListWidget::item:selected {
    background-color: #a7f3d0;
    color: #064e3b;
}
QTabWidget::pane {
    border: 1px solid #d4d4d8;
    background-color: #ffffff;
}
QTabBar::tab {
    background-color: #e4e4e7;
    color: #52525b;
    padding: 7px 14px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background-color: #ffffff;
    color: #18181b;
}
"""