#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Python代码行数统计工具
支持拖拽目录和.py文件，统计代码行数
"""

import sys
import os
import re
from pathlib import Path
from typing import Dict, List, Tuple
from PyQt5.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, 
                             QWidget, QLabel, QTextEdit, QPushButton, QTreeWidget, 
                             QTreeWidgetItem, QSplitter, QGroupBox, QProgressBar,
                             QFileDialog, QMessageBox, QHeaderView)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QMimeData
from PyQt5.QtGui import QFont, QDragEnterEvent, QDropEvent


class CodeCounter:
    """代码行数统计器"""
    
    @staticmethod
    def count_lines(file_path: str) -> Dict[str, int]:
        """
        统计单个Python文件的代码行数
        返回: {'total': 总行数, 'code': 代码行数, 'comment': 注释行数, 'blank': 空行数}
        """
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
        except Exception:
            return {'total': 0, 'code': 0, 'comment': 0, 'blank': 0}
        
        total_lines = len(lines)
        code_lines = 0
        comment_lines = 0
        blank_lines = 0
        
        in_multiline_string = False
        multiline_quote = None
        
        for line in lines:
            stripped = line.strip()
            
            # 空行
            if not stripped:
                blank_lines += 1
                continue
            
            # 处理多行字符串
            if in_multiline_string:
                if multiline_quote in stripped:
                    # 检查是否是字符串结束
                    quote_count = stripped.count(multiline_quote)
                    if quote_count % 2 == 1:  # 奇数个引号，字符串结束
                        in_multiline_string = False
                        multiline_quote = None
                comment_lines += 1
                continue
            
            # 检查多行字符串开始
            if '"""' in stripped or "'''" in stripped:
                if '"""' in stripped:
                    quote = '"""'
                else:
                    quote = "'''"
                
                quote_count = stripped.count(quote)
                if quote_count == 1:  # 单个引号，开始多行字符串
                    in_multiline_string = True
                    multiline_quote = quote
                    comment_lines += 1
                    continue
                elif quote_count == 2:  # 两个引号，单行字符串
                    pass  # 继续处理为代码行
            
            # 单行注释
            if stripped.startswith('#'):
                comment_lines += 1
                continue
            
            # 行末注释的情况，仍算作代码行
            code_lines += 1
        
        return {
            'total': total_lines,
            'code': code_lines,
            'comment': comment_lines,
            'blank': blank_lines
        }
    
    @staticmethod
    def scan_directory(directory: str) -> List[str]:
        """扫描目录，返回所有.py文件的路径"""
        py_files = []
        try:
            for root, dirs, files in os.walk(directory):
                for file in files:
                    if file.endswith('.py'):
                        py_files.append(os.path.join(root, file))
        except Exception:
            pass
        return py_files


class CounterThread(QThread):
    """后台统计线程"""
    progress_updated = pyqtSignal(int, int)  # 当前进度, 总数
    file_processed = pyqtSignal(str, dict)   # 文件路径, 统计结果
    directory_processed = pyqtSignal(str, dict)  # 目录路径, 汇总结果
    finished = pyqtSignal()
    
    def __init__(self, paths: List[str]):
        super().__init__()
        self.paths = paths
        self.counter = CodeCounter()
    
    def run(self):
        """执行统计任务"""
        all_files = []
        directory_stats = {}
        
        # 收集所有需要处理的文件
        for path in self.paths:
            if os.path.isfile(path) and path.endswith('.py'):
                all_files.append(path)
            elif os.path.isdir(path):
                py_files = self.counter.scan_directory(path)
                all_files.extend(py_files)
                directory_stats[path] = py_files
        
        total_files = len(all_files)
        
        # 统计每个文件
        for i, file_path in enumerate(all_files):
            stats = self.counter.count_lines(file_path)
            self.file_processed.emit(file_path, stats)
            self.progress_updated.emit(i + 1, total_files)
        
        # 统计每个目录的汇总信息
        for dir_path, files in directory_stats.items():
            total_stats = {'total': 0, 'code': 0, 'comment': 0, 'blank': 0}
            for file_path in files:
                file_stats = self.counter.count_lines(file_path)
                for key in total_stats:
                    total_stats[key] += file_stats[key]
            total_stats['file_count'] = len(files)
            self.directory_processed.emit(dir_path, total_stats)
        
        self.finished.emit()


class DropArea(QLabel):
    """支持拖拽的区域"""
    files_dropped = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignCenter)
        self.setText("拖拽Python文件或目录到这里\n支持.py文件和文件夹")
        self.setStyleSheet("""
            QLabel {
                border: 2px dashed #aaa;
                border-radius: 10px;
                background-color: #f9f9f9;
                color: #666;
                font-size: 16px;
                padding: 40px;
            }
            QLabel:hover {
                border-color: #0078d4;
                background-color: #f0f8ff;
            }
        """)
        self.setMinimumHeight(150)
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet("""
                QLabel {
                    border: 2px dashed #0078d4;
                    border-radius: 10px;
                    background-color: #e6f3ff;
                    color: #0078d4;
                    font-size: 16px;
                    padding: 40px;
                }
            """)
    
    def dragLeaveEvent(self, event):
        self.setStyleSheet("""
            QLabel {
                border: 2px dashed #aaa;
                border-radius: 10px;
                background-color: #f9f9f9;
                color: #666;
                font-size: 16px;
                padding: 40px;
            }
            QLabel:hover {
                border-color: #0078d4;
                background-color: #f0f8ff;
            }
        """)
    
    def dropEvent(self, event: QDropEvent):
        files = []
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if os.path.exists(file_path):
                files.append(file_path)
        
        if files:
            self.files_dropped.emit(files)
        
        self.dragLeaveEvent(event)


class MainWindow(QMainWindow):
    """主窗口"""
    
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.file_stats = {}  # 存储文件统计结果
        self.dir_stats = {}   # 存储目录统计结果
    
    def init_ui(self):
        """初始化界面"""
        self.setWindowTitle("Python代码行数统计工具")
        self.setGeometry(100, 100, 1000, 700)
        
        # 创建中央widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QVBoxLayout(central_widget)
        
        # 拖拽区域
        drop_group = QGroupBox("拖拽区域")
        drop_layout = QVBoxLayout(drop_group)
        
        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self.process_files)
        drop_layout.addWidget(self.drop_area)
        
        # 按钮区域
        button_layout = QHBoxLayout()
        self.select_files_btn = QPushButton("选择文件")
        self.select_dirs_btn = QPushButton("选择目录")
        self.clear_btn = QPushButton("清空结果")
        self.export_btn = QPushButton("导出结果")
        
        self.select_files_btn.clicked.connect(self.select_files)
        self.select_dirs_btn.clicked.connect(self.select_directories)
        self.clear_btn.clicked.connect(self.clear_results)
        self.export_btn.clicked.connect(self.export_results)
        
        button_layout.addWidget(self.select_files_btn)
        button_layout.addWidget(self.select_dirs_btn)
        button_layout.addStretch()
        button_layout.addWidget(self.clear_btn)
        button_layout.addWidget(self.export_btn)
        
        drop_layout.addLayout(button_layout)
        main_layout.addWidget(drop_group)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
        # 结果显示区域
        results_group = QGroupBox("统计结果")
        results_layout = QVBoxLayout(results_group)
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        
        # 文件列表
        self.file_tree = QTreeWidget()
        self.file_tree.setHeaderLabels(["文件/目录", "总行数", "代码行数", "注释行数", "空行数", "文件数"])
        self.file_tree.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        splitter.addWidget(self.file_tree)
        
        # 详细信息
        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setMaximumWidth(300)
        splitter.addWidget(self.detail_text)
        
        splitter.setSizes([700, 300])
        results_layout.addWidget(splitter)
        main_layout.addWidget(results_group)
        
        # 设置样式
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #cccccc;
                border-radius: 5px;
                margin-top: 1ex;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
            QTreeWidget {
                background-color: white;
                border: 1px solid #ddd;
                border-radius: 4px;
            }
            QTextEdit {
                background-color: white;
                border: 1px solid #ddd;
                border-radius: 4px;
            }
        """)
    
    def select_files(self):
        """选择文件"""
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择Python文件", "", "Python Files (*.py)"
        )
        if files:
            self.process_files(files)
    
    def select_directories(self):
        """选择目录"""
        directory = QFileDialog.getExistingDirectory(self, "选择目录")
        if directory:
            self.process_files([directory])
    
    def process_files(self, paths: List[str]):
        """处理文件/目录"""
        if not paths:
            return
        
        # 显示进度条
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # 创建并启动统计线程
        self.counter_thread = CounterThread(paths)
        self.counter_thread.progress_updated.connect(self.update_progress)
        self.counter_thread.file_processed.connect(self.add_file_result)
        self.counter_thread.directory_processed.connect(self.add_directory_result)
        self.counter_thread.finished.connect(self.counting_finished)
        self.counter_thread.start()
    
    def update_progress(self, current: int, total: int):
        """更新进度条"""
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
    
    def add_file_result(self, file_path: str, stats: Dict[str, int]):
        """添加文件统计结果"""
        self.file_stats[file_path] = stats
        
        # 添加到树形控件
        item = QTreeWidgetItem([
            os.path.basename(file_path),
            str(stats['total']),
            str(stats['code']),
            str(stats['comment']),
            str(stats['blank']),
            "1"
        ])
        item.setData(0, Qt.UserRole, file_path)  # 存储完整路径
        self.file_tree.addTopLevelItem(item)
    
    def add_directory_result(self, dir_path: str, stats: Dict[str, int]):
        """添加目录统计结果"""
        self.dir_stats[dir_path] = stats
        
        # 添加到树形控件
        item = QTreeWidgetItem([
            f"📁 {os.path.basename(dir_path)}",
            str(stats['total']),
            str(stats['code']),
            str(stats['comment']),
            str(stats['blank']),
            str(stats['file_count'])
        ])
        item.setData(0, Qt.UserRole, dir_path)
        
        # 设置目录项的样式
        font = QFont()
        font.setBold(True)
        for i in range(6):
            item.setFont(i, font)
        
        self.file_tree.addTopLevelItem(item)
    
    def counting_finished(self):
        """统计完成"""
        self.progress_bar.setVisible(False)
        
        # 更新详细信息
        total_files = len(self.file_stats)
        total_dirs = len(self.dir_stats)
        
        if total_files > 0 or total_dirs > 0:
            # 计算总计
            total_stats = {'total': 0, 'code': 0, 'comment': 0, 'blank': 0}
            for stats in self.file_stats.values():
                for key in total_stats:
                    total_stats[key] += stats[key]
            
            detail_text = f"""统计完成！

📊 总体统计:
• 处理文件数: {total_files}
• 处理目录数: {total_dirs}
• 总行数: {total_stats['total']}
• 代码行数: {total_stats['code']}
• 注释行数: {total_stats['comment']}
• 空行数: {total_stats['blank']}

💡 提示:
• 双击文件查看详细信息
• 使用导出功能保存结果
"""
            self.detail_text.setText(detail_text)
    
    def clear_results(self):
        """清空结果"""
        self.file_tree.clear()
        self.detail_text.clear()
        self.file_stats.clear()
        self.dir_stats.clear()
    
    def export_results(self):
        """导出结果"""
        if not self.file_stats and not self.dir_stats:
            QMessageBox.information(self, "提示", "没有可导出的数据")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存统计结果", "code_stats.txt", "Text Files (*.txt)"
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("Python代码行数统计报告\n")
                    f.write("=" * 50 + "\n\n")
                    
                    # 目录统计
                    if self.dir_stats:
                        f.write("目录统计:\n")
                        f.write("-" * 30 + "\n")
                        for dir_path, stats in self.dir_stats.items():
                            f.write(f"目录: {dir_path}\n")
                            f.write(f"  文件数: {stats['file_count']}\n")
                            f.write(f"  总行数: {stats['total']}\n")
                            f.write(f"  代码行数: {stats['code']}\n")
                            f.write(f"  注释行数: {stats['comment']}\n")
                            f.write(f"  空行数: {stats['blank']}\n\n")
                    
                    # 文件统计
                    if self.file_stats:
                        f.write("文件统计:\n")
                        f.write("-" * 30 + "\n")
                        for file_path, stats in self.file_stats.items():
                            f.write(f"文件: {file_path}\n")
                            f.write(f"  总行数: {stats['total']}\n")
                            f.write(f"  代码行数: {stats['code']}\n")
                            f.write(f"  注释行数: {stats['comment']}\n")
                            f.write(f"  空行数: {stats['blank']}\n\n")
                
                QMessageBox.information(self, "成功", f"结果已导出到: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导出失败: {str(e)}")


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Python代码行数统计工具")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()