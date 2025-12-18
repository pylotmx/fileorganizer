import os
import sys
import json
import shutil
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Callable
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import send2trash

"""
PyLoT File Organizer - Organizador de Archivos
Creado por PyLoT

Un organizador de archivos de dos paneles con estilo terminal retro.
"""


# ============================================================================
# CONFIGURACIÓN Y CONSTANTES
# ============================================================================

APP_NAME = "PyLoT File Organizer"
AUTHOR = "Creado por PyLoT"
VERSION = "1.0.0"
CONFIG_FILE = "pylot_config.json"
LOG_FILE = "pylot_organizer.log"

# Directorios protegidos del sistema (Windows)
PROTECTED_DIRS = [
    "C:\\Windows",
    "C:\\Program Files",
    "C:\\Program Files (x86)",
    "C:\\System32",
    "C:\\Windows\\System32",
    "C:\\$Recycle.Bin",
    "C:\\Recovery",
    "C:\\ProgramData",
]

# Colores por defecto (tema neón)
DEFAULT_COLORS = {
    "bg": "#0a0a0a",
    "fg": "#00ff00",
    "accent1": "#00ffff",
    "accent2": "#ff00ff",
    "accent3": "#ffff00",
    "selection_bg": "#003300",
    "selection_fg": "#00ff00",
    "button_bg": "#1a1a1a",
    "button_fg": "#00ffff",
    "header_fg": "#ff00ff",
    "error": "#ff3333",
    "success": "#33ff33",
    "warning": "#ffaa00",
}

# Arte ASCII del logo
ASCII_LOGO = r"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║  ██████╗ ██╗   ██╗██╗      ██████╗ ████████╗    ███████╗██╗██╗     ███████╗   ║
║  ██╔══██╗╚██╗ ██╔╝██║     ██╔═══██╗╚══██╔══╝    ██╔════╝██║██║     ██╔════╝   ║
║  ██████╔╝ ╚████╔╝ ██║     ██║   ██║   ██║       █████╗  ██║██║     █████╗     ║
║  ██╔═══╝   ╚██╔╝  ██║     ██║   ██║   ██║       ██╔══╝  ██║██║     ██╔══╝     ║
║  ██║        ██║   ███████╗╚██████╔╝   ██║       ██║     ██║███████╗███████╗   ║
║  ╚═╝        ╚═╝   ╚══════╝ ╚═════╝    ╚═╝       ╚═╝     ╚═╝╚══════╝╚══════╝   ║
║                    ╔═══════════════════════════════════════╗                  ║
║                    ║   O R G A N I Z A D O R              ║                  ║
║                    ╚═══════════════════════════════════════╝                  ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""

# ============================================================================
# UTILIDADES (utils.py)
# ============================================================================

class Utils:
    """Utilidades generales para el organizador."""
    
    @staticmethod
    def setup_logging() -> logging.Logger:
        """Configura el sistema de logging."""
        logger = logging.getLogger("PyLoT")
        logger.setLevel(logging.DEBUG)
        
        # Handler para archivo
        file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        
        # Handler para consola
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # Formato
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        return logger
    
    @staticmethod
    def format_size(size_bytes: int) -> str:
        """Formatea el tamaño en bytes a una cadena legible."""
        if size_bytes < 0:
            return "N/A"
        
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"
    
    @staticmethod
    def format_date(timestamp: float) -> str:
        """Formatea un timestamp a fecha legible."""
        try:
            dt = datetime.fromtimestamp(timestamp)
            return dt.strftime("%d/%m/%Y %H:%M")
        except (ValueError, OSError):
            return "N/A"
    
    @staticmethod
    def is_protected_path(path: str) -> bool:
        """Verifica si una ruta es un directorio protegido del sistema."""
        path_lower = os.path.normpath(path).lower()
        for protected in PROTECTED_DIRS:
            if path_lower.startswith(protected.lower()):
                return True
        return False
    
    @staticmethod
    def validate_path(path: str) -> tuple[bool, str]:
        """Valida una ruta y retorna (válido, mensaje)."""
        if not path:
            return False, "La ruta no puede estar vacía"
        
        if not os.path.exists(path):
            return False, f"La ruta no existe: {path}"
        
        if not os.path.isdir(path):
            return False, f"La ruta no es un directorio: {path}"
        
        return True, "Ruta válida"
    
    @staticmethod
    def safe_path_join(*args) -> str:
        """Une rutas de forma segura."""
        return os.path.normpath(os.path.join(*args))


# ============================================================================
# OPERACIONES DE ARCHIVOS (file_ops.py)
# ============================================================================

class FileOperations:
    """Manejador de operaciones de archivos."""
    
    def __init__(self, logger: logging.Logger):
        self.logger = logger
    
    def get_file_info(self, filepath: str) -> dict:
        """Obtiene información de un archivo."""
        try:
            stat_info = os.stat(filepath)
            name = os.path.basename(filepath)
            is_dir = os.path.isdir(filepath)
            
            return {
                "name": name,
                "path": filepath,
                "extension": "" if is_dir else os.path.splitext(name)[1],
                "size": 0 if is_dir else stat_info.st_size,
                "modified": stat_info.st_mtime,
                "is_dir": is_dir,
            }
        except (OSError, PermissionError) as e:
            self.logger.error(f"Error obteniendo info de {filepath}: {e}")
            return {
                "name": os.path.basename(filepath),
                "path": filepath,
                "extension": "",
                "size": -1,
                "modified": 0,
                "is_dir": False,
                "error": str(e),
            }
    
    def list_directory(self, path: str) -> List[dict]:
        """Lista el contenido de un directorio."""
        items = []
        try:
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                items.append(self.get_file_info(item_path))
        except PermissionError:
            self.logger.error(f"Permiso denegado para listar: {path}")
        except OSError as e:
            self.logger.error(f"Error listando directorio {path}: {e}")
        
        return items
    
    def move_file(self, source: str, dest_dir: str, overwrite: bool = False) -> tuple[bool, str]:
        """Mueve un archivo o directorio."""
        try:
            if Utils.is_protected_path(source):
                return False, f"No se puede mover un directorio protegido del sistema: {source}"
            
            filename = os.path.basename(source)
            dest_path = os.path.join(dest_dir, filename)
            
            if os.path.exists(dest_path):
                if not overwrite:
                    return False, f"El archivo ya existe en el destino: {filename}"
                if os.path.isdir(dest_path):
                    shutil.rmtree(dest_path)
                else:
                    os.remove(dest_path)
            
            shutil.move(source, dest_path)
            self.logger.info(f"Movido: {source} → {dest_path}")
            return True, f"Movido exitosamente: {filename}"
            
        except PermissionError:
            msg = f"Permiso denegado al mover: {source}"
            self.logger.error(msg)
            return False, msg
        except Exception as e:
            msg = f"Error al mover {source}: {str(e)}"
            self.logger.error(msg)
            return False, msg
    
    def copy_file(self, source: str, dest_dir: str, overwrite: bool = False) -> tuple[bool, str]:
        """Copia un archivo o directorio."""
        try:
            filename = os.path.basename(source)
            dest_path = os.path.join(dest_dir, filename)
            
            if os.path.exists(dest_path):
                if not overwrite:
                    return False, f"El archivo ya existe en el destino: {filename}"
                if os.path.isdir(dest_path):
                    shutil.rmtree(dest_path)
                else:
                    os.remove(dest_path)
            
            if os.path.isdir(source):
                shutil.copytree(source, dest_path)
            else:
                shutil.copy2(source, dest_path)
            
            self.logger.info(f"Copiado: {source} → {dest_path}")
            return True, f"Copiado exitosamente: {filename}"
            
        except PermissionError:
            msg = f"Permiso denegado al copiar: {source}"
            self.logger.error(msg)
            return False, msg
        except Exception as e:
            msg = f"Error al copiar {source}: {str(e)}"
            self.logger.error(msg)
            return False, msg
    
    def delete_file(self, filepath: str, use_recycle: bool = True) -> tuple[bool, str]:
        """Elimina un archivo o directorio."""
        try:
            if Utils.is_protected_path(filepath):
                return False, f"No se puede eliminar un directorio protegido del sistema: {filepath}"
            
            filename = os.path.basename(filepath)
            
            if use_recycle:
                send2trash.send2trash(filepath)
                self.logger.info(f"Enviado a la papelera: {filepath}")
                return True, f"Enviado a la papelera: {filename}"
            else:
                if os.path.isdir(filepath):
                    shutil.rmtree(filepath)
                else:
                    os.remove(filepath)
                self.logger.info(f"Eliminado permanentemente: {filepath}")
                return True, f"Eliminado permanentemente: {filename}"
                
        except PermissionError:
            msg = f"Permiso denegado al eliminar: {filepath}"
            self.logger.error(msg)
            return False, msg
        except Exception as e:
            msg = f"Error al eliminar {filepath}: {str(e)}"
            self.logger.error(msg)
            return False, msg
    
    def rename_file(self, filepath: str, new_name: str) -> tuple[bool, str]:
        """Renombra un archivo o directorio."""
        try:
            if Utils.is_protected_path(filepath):
                return False, "No se puede renombrar un directorio protegido del sistema"
            
            parent_dir = os.path.dirname(filepath)
            new_path = os.path.join(parent_dir, new_name)
            
            if os.path.exists(new_path):
                return False, f"Ya existe un archivo con ese nombre: {new_name}"
            
            os.rename(filepath, new_path)
            self.logger.info(f"Renombrado: {filepath} → {new_path}")
            return True, f"Renombrado exitosamente a: {new_name}"
            
        except PermissionError:
            msg = f"Permiso denegado al renombrar: {filepath}"
            self.logger.error(msg)
            return False, msg
        except Exception as e:
            msg = f"Error al renombrar: {str(e)}"
            self.logger.error(msg)
            return False, msg
    
    def create_folder(self, parent_dir: str, folder_name: str) -> tuple[bool, str]:
        """Crea una nueva carpeta."""
        try:
            new_path = os.path.join(parent_dir, folder_name)
            
            if os.path.exists(new_path):
                return False, f"Ya existe una carpeta con ese nombre: {folder_name}"
            
            os.makedirs(new_path)
            self.logger.info(f"Carpeta creada: {new_path}")
            return True, f"Carpeta creada: {folder_name}"
            
        except PermissionError:
            msg = f"Permiso denegado para crear carpeta en: {parent_dir}"
            self.logger.error(msg)
            return False, msg
        except Exception as e:
            msg = f"Error al crear carpeta: {str(e)}"
            self.logger.error(msg)
            return False, msg


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

class ConfigManager:
    """Manejador de configuración."""
    
    def __init__(self, config_file: str = CONFIG_FILE):
        self.config_file = config_file
        self.config = self.load()
    
    def load(self) -> dict:
        """Carga la configuración desde el archivo."""
        default_config = {
            "last_source_folder": str(Path.home()),
            "last_dest_folder": str(Path.home()),
            "window_width": 1400,
            "window_height": 800,
            "colors": DEFAULT_COLORS.copy(),
            "font_family": "Consolas",
            "font_size": 10,
        }
        
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    # Merge con defaults para asegurar todas las claves
                    for key, value in default_config.items():
                        if key not in loaded:
                            loaded[key] = value
                    return loaded
        except (json.JSONDecodeError, IOError):
            pass
        
        return default_config
    
    def save(self):
        """Guarda la configuración al archivo."""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"Error guardando configuración: {e}")
    
    def get(self, key: str, default=None):
        """Obtiene un valor de configuración."""
        return self.config.get(key, default)
    
    def set(self, key: str, value):
        """Establece un valor de configuración."""
        self.config[key] = value
        self.save()


# ============================================================================
# INTERFAZ DE USUARIO (ui.py)
# ============================================================================

class FileListPanel(ttk.Frame):
    """Panel de lista de archivos."""
    
    def __init__(self, parent, title: str, file_ops: FileOperations, 
                 config: ConfigManager, on_status_update: Callable):
        super().__init__(parent)
        
        self.file_ops = file_ops
        self.config = config
        self.on_status_update = on_status_update
        self.current_path = ""
        self.title = title
        self.selected_items = []
        
        self.colors = config.get("colors", DEFAULT_COLORS)
        self.font_family = config.get("font_family", "Consolas")
        self.font_size = config.get("font_size", 10)
        
        self.setup_ui()
        self.setup_bindings()
    
    def setup_ui(self):
        """Configura la interfaz del panel."""
        # Frame principal con estilo terminal
        self.configure(style="Terminal.TFrame")
        
        # Header del panel
        header_frame = tk.Frame(self, bg=self.colors["bg"])
        header_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.title_label = tk.Label(
            header_frame,
            text=f"═══ {self.title} ═══",
            font=(self.font_family, 12, "bold"),
            fg=self.colors["header_fg"],
            bg=self.colors["bg"]
        )
        self.title_label.pack(side=tk.LEFT)
        
        # Frame de ruta y botón de selección
        path_frame = tk.Frame(self, bg=self.colors["bg"])
        path_frame.pack(fill=tk.X, padx=5, pady=2)
        
        self.path_label = tk.Label(
            path_frame,
            text="📁 ",
            font=(self.font_family, self.font_size),
            fg=self.colors["accent1"],
            bg=self.colors["bg"]
        )
        self.path_label.pack(side=tk.LEFT)
        
        self.path_entry = tk.Entry(
            path_frame,
            font=(self.font_family, self.font_size),
            fg=self.colors["fg"],
            bg=self.colors["button_bg"],
            insertbackground=self.colors["fg"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=self.colors["accent1"]
        )
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.path_entry.bind('<Return>', self.on_path_enter)
        
        self.browse_btn = tk.Button(
            path_frame,
            text="📂 Examinar",
            font=(self.font_family, self.font_size - 1),
            fg=self.colors["button_fg"],
            bg=self.colors["button_bg"],
            activeforeground=self.colors["fg"],
            activebackground=self.colors["selection_bg"],
            relief=tk.FLAT,
            cursor="hand2",
            command=self.browse_folder
        )
        self.browse_btn.pack(side=tk.RIGHT, padx=2)
        
        # Frame de búsqueda
        search_frame = tk.Frame(self, bg=self.colors["bg"])
        search_frame.pack(fill=tk.X, padx=5, pady=2)
        
        tk.Label(
            search_frame,
            text="🔍 Buscar:",
            font=(self.font_family, self.font_size),
            fg=self.colors["accent2"],
            bg=self.colors["bg"]
        ).pack(side=tk.LEFT)
        
        self.search_var = tk.StringVar()
        self.search_var.trace('w', self.on_search_change)
        
        self.search_entry = tk.Entry(
            search_frame,
            textvariable=self.search_var,
            font=(self.font_family, self.font_size),
            fg=self.colors["fg"],
            bg=self.colors["button_bg"],
            insertbackground=self.colors["fg"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=self.colors["accent2"]
        )
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        
        self.clear_search_btn = tk.Button(
            search_frame,
            text="✕",
            font=(self.font_family, self.font_size - 1),
            fg=self.colors["error"],
            bg=self.colors["button_bg"],
            activeforeground=self.colors["fg"],
            activebackground=self.colors["selection_bg"],
            relief=tk.FLAT,
            cursor="hand2",
            command=self.clear_search
        )
        self.clear_search_btn.pack(side=tk.RIGHT)
        
        # Treeview para la lista de archivos
        tree_frame = tk.Frame(self, bg=self.colors["bg"])
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Configurar estilo del Treeview
        style = ttk.Style()
        style.configure(
            "Terminal.Treeview",
            background=self.colors["bg"],
            foreground=self.colors["fg"],
            fieldbackground=self.colors["bg"],
            font=(self.font_family, self.font_size)
        )
        style.configure(
            "Terminal.Treeview.Heading",
            background=self.colors["button_bg"],
            foreground=self.colors["accent1"],
            font=(self.font_family, self.font_size, "bold")
        )
        style.map(
            "Terminal.Treeview",
            background=[('selected', self.colors["selection_bg"])],
            foreground=[('selected', self.colors["selection_fg"])]
        )
        
        columns = ("name", "ext", "size", "modified")
        self.tree = ttk.Treeview(
            tree_frame,
            columns=columns,
            show="headings",
            style="Terminal.Treeview",
            selectmode="extended"
        )
        
        # Configurar columnas
        self.tree.heading("name", text="Nombre", command=lambda: self.sort_by("name"))
        self.tree.heading("ext", text="Ext", command=lambda: self.sort_by("ext"))
        self.tree.heading("size", text="Tamaño", command=lambda: self.sort_by("size"))
        self.tree.heading("modified", text="Modificado", command=lambda: self.sort_by("modified"))
        
        self.tree.column("name", width=200, minwidth=100)
        self.tree.column("ext", width=60, minwidth=40)
        self.tree.column("size", width=80, minwidth=60)
        self.tree.column("modified", width=120, minwidth=80)
        
        # Scrollbars
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        # Grid layout
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        # Botones de acción rápida
        action_frame = tk.Frame(self, bg=self.colors["bg"])
        action_frame.pack(fill=tk.X, padx=5, pady=5)
        
        actions = [
            ("📁 Nueva carpeta", self.create_folder),
            ("✏️ Renombrar", self.rename_selected),
            ("🗑️ Eliminar", self.delete_selected),
            ("🔄 Actualizar", self.refresh),
        ]
        
        for text, command in actions:
            btn = tk.Button(
                action_frame,
                text=text,
                font=(self.font_family, self.font_size - 1),
                fg=self.colors["button_fg"],
                bg=self.colors["button_bg"],
                activeforeground=self.colors["fg"],
                activebackground=self.colors["selection_bg"],
                relief=tk.FLAT,
                cursor="hand2",
                command=command
            )
            btn.pack(side=tk.LEFT, padx=2)
        
        # Info del panel
        self.info_label = tk.Label(
            self,
            text="",
            font=(self.font_family, self.font_size - 1),
            fg=self.colors["accent3"],
            bg=self.colors["bg"],
            anchor="w"
        )
        self.info_label.pack(fill=tk.X, padx=5, pady=2)
        
        # Almacenar datos para ordenación
        self.sort_column = "name"
        self.sort_reverse = False
        self.all_items = []
    
    def setup_bindings(self):
        """Configura los bindings de eventos."""
        self.tree.bind('<Double-1>', self.on_double_click)
        self.tree.bind('<Return>', self.on_enter)
        self.tree.bind('<Delete>', self.on_delete)
        self.tree.bind('<Button-3>', self.show_context_menu)
        self.tree.bind('<<TreeviewSelect>>', self.on_selection_change)
        
        # Drag and drop
        self.tree.bind('<ButtonPress-1>', self.on_drag_start)
        self.tree.bind('<B1-Motion>', self.on_drag_motion)
        self.tree.bind('<ButtonRelease-1>', self.on_drag_end)
        
        self.drag_data = {"items": [], "x": 0, "y": 0}
    
    def on_path_enter(self, event=None):
        """Maneja Enter en el campo de ruta."""
        path = self.path_entry.get().strip()
        self.set_path(path)
    
    def browse_folder(self):
        """Abre el diálogo de selección de carpeta."""
        initial_dir = self.current_path if self.current_path else str(Path.home())
        folder = filedialog.askdirectory(
            title=f"Seleccionar {self.title}",
            initialdir=initial_dir
        )
        if folder:
            self.set_path(folder)
    
    def set_path(self, path: str):
        """Establece la ruta del panel."""
        valid, msg = Utils.validate_path(path)
        if not valid:
            messagebox.showerror("Error", msg)
            return False
        
        self.current_path = path
        self.path_entry.delete(0, tk.END)
        self.path_entry.insert(0, path)
        self.refresh()
        return True
    
    def refresh(self):
        """Actualiza la lista de archivos."""
        if not self.current_path:
            return
        
        # Limpiar lista
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        # Obtener archivos
        self.all_items = self.file_ops.list_directory(self.current_path)
        
        # Añadir elemento para subir al directorio padre
        parent_path = os.path.dirname(self.current_path)
        if parent_path != self.current_path:  # No estamos en la raíz
            self.tree.insert("", 0, values=("[..]", "", "", ""), tags=("parent",))
        
        # Aplicar filtro si hay búsqueda
        self.apply_filter()
        
        # Actualizar info
        self.update_info()
        self.on_status_update(f"Actualizado: {self.current_path}")
    
    def apply_filter(self):
        """Aplica el filtro de búsqueda."""
        search_term = self.search_var.get().lower()
        
        # Limpiar items actuales excepto ".."
        for item in self.tree.get_children():
            values = self.tree.item(item, 'values')
            if values and values[0] != "[..]":
                self.tree.delete(item)
        
        # Filtrar y ordenar items
        filtered_items = [
            item for item in self.all_items
            if not search_term or search_term in item["name"].lower()
        ]
        
        # Ordenar
        filtered_items = self.sort_items(filtered_items)
        
        # Insertar items
        for item in filtered_items:
            icon = "📁 " if item["is_dir"] else "📄 "
            name = icon + item["name"]
            ext = "" if item["is_dir"] else item["extension"]
            size = "<DIR>" if item["is_dir"] else Utils.format_size(item["size"])
            modified = Utils.format_date(item["modified"])
            
            tags = ("folder",) if item["is_dir"] else ("file",)
            self.tree.insert("", tk.END, values=(name, ext, size, modified), tags=tags)
    
    def sort_items(self, items: List[dict]) -> List[dict]:
        """Ordena los items según la columna actual."""
        # Separar carpetas y archivos
        folders = [i for i in items if i["is_dir"]]
        files = [i for i in items if not i["is_dir"]]
        
        key_map = {
            "name": lambda x: x["name"].lower(),
            "ext": lambda x: x["extension"].lower(),
            "size": lambda x: x["size"],
            "modified": lambda x: x["modified"],
        }
        
        key_func = key_map.get(self.sort_column, key_map["name"])
        
        folders.sort(key=key_func, reverse=self.sort_reverse)
        files.sort(key=key_func, reverse=self.sort_reverse)
        
        return folders + files
    
    def sort_by(self, column: str):
        """Ordena por una columna."""
        if self.sort_column == column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = column
            self.sort_reverse = False
        
        self.apply_filter()
    
    def on_search_change(self, *args):
        """Maneja cambios en el campo de búsqueda."""
        self.apply_filter()
    
    def clear_search(self):
        """Limpia el campo de búsqueda."""
        self.search_var.set("")
    
    def on_selection_change(self, event=None):
        """Maneja cambios en la selección."""
        self.selected_items = self.get_selected_paths()
        self.update_info()
    
    def get_selected_paths(self) -> List[str]:
        """Obtiene las rutas de los items seleccionados."""
        paths = []
        for item_id in self.tree.selection():
            values = self.tree.item(item_id, 'values')
            if values and values[0] != "[..]":
                name = values[0].replace("📁 ", "").replace("📄 ", "")
                path = os.path.join(self.current_path, name)
                paths.append(path)
        return paths
    
    def update_info(self):
        """Actualiza la etiqueta de información."""
        total = len(self.all_items)
        selected = len(self.selected_items)
        folders = sum(1 for i in self.all_items if i["is_dir"])
        files = total - folders
        
        self.info_label.config(
            text=f"📊 {folders} carpetas, {files} archivos | Seleccionados: {selected}"
        )
    
    def on_double_click(self, event):
        """Maneja doble clic en un item."""
        self.open_selected()
    
    def on_enter(self, event):
        """Maneja la tecla Enter."""
        self.open_selected()
    
    def open_selected(self):
        """Abre el item seleccionado."""
        selection = self.tree.selection()
        if not selection:
            return
        
        values = self.tree.item(selection[0], 'values')
        if not values:
            return
        
        name = values[0]
        
        # Navegar al directorio padre
        if name == "[..]":
            parent = os.path.dirname(self.current_path)
            if parent:
                self.set_path(parent)
            return
        
        # Quitar iconos
        name = name.replace("📁 ", "").replace("📄 ", "")
        path = os.path.join(self.current_path, name)
        
        if os.path.isdir(path):
            self.set_path(path)
        else:
            # Abrir archivo con la aplicación predeterminada
            try:
                os.startfile(path)
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo abrir el archivo: {e}")
    
    def on_delete(self, event):
        """Maneja la tecla Delete."""
        self.delete_selected()
    
    def delete_selected(self):
        """Elimina los items seleccionados."""
        paths = self.get_selected_paths()
        if not paths:
            messagebox.showinfo("Información", "No hay elementos seleccionados para eliminar.")
            return
        
        count = len(paths)
        msg = f"¿Está seguro de que desea eliminar {count} elemento(s)?\n"
        msg += "Se enviarán a la papelera de reciclaje."
        
        if not messagebox.askyesno("Confirmar eliminación", msg):
            return
        
        errors = []
        for path in paths:
            success, message = self.file_ops.delete_file(path, use_recycle=True)
            if not success:
                errors.append(message)
        
        self.refresh()
        
        if errors:
            messagebox.showerror("Errores", "\n".join(errors))
        else:
            self.on_status_update(f"Eliminados {count} elemento(s)")
    
    def create_folder(self):
        """Crea una nueva carpeta."""
        if not self.current_path:
            messagebox.showinfo("Información", "Primero seleccione una carpeta.")
            return
        
        name = simpledialog.askstring(
            "Nueva carpeta",
            "Nombre de la nueva carpeta:",
            parent=self
        )
        
        if not name:
            return
        
        success, message = self.file_ops.create_folder(self.current_path, name)
        
        if success:
            self.refresh()
            self.on_status_update(message)
        else:
            messagebox.showerror("Error", message)
    
    def rename_selected(self):
        """Renombra el item seleccionado."""
        paths = self.get_selected_paths()
        if len(paths) != 1:
            messagebox.showinfo("Información", "Seleccione exactamente un elemento para renombrar.")
            return
        
        old_path = paths[0]
        old_name = os.path.basename(old_path)
        
        new_name = simpledialog.askstring(
            "Renombrar",
            "Nuevo nombre:",
            initialvalue=old_name,
            parent=self
        )
        
        if not new_name or new_name == old_name:
            return
        
        success, message = self.file_ops.rename_file(old_path, new_name)
        
        if success:
            self.refresh()
            self.on_status_update(message)
        else:
            messagebox.showerror("Error", message)
    
    def show_context_menu(self, event):
        """Muestra el menú contextual."""
        # Seleccionar item bajo el cursor
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
        
        menu = tk.Menu(self, tearoff=0, bg=self.colors["bg"], fg=self.colors["fg"])
        menu.add_command(label="📂 Abrir", command=self.open_selected)
        menu.add_separator()
        menu.add_command(label="✏️ Renombrar", command=self.rename_selected)
        menu.add_command(label="🗑️ Eliminar", command=self.delete_selected)
        menu.add_separator()
        menu.add_command(label="📁 Nueva carpeta", command=self.create_folder)
        menu.add_command(label="🔄 Actualizar", command=self.refresh)
        
        menu.post(event.x_root, event.y_root)
    
    # Drag and drop básico
    def on_drag_start(self, event):
        """Inicia el arrastre."""
        self.drag_data["items"] = self.get_selected_paths()
        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y
    
    def on_drag_motion(self, event):
        """Durante el arrastre."""
        pass  # Podría mostrar un indicador visual
    
    def on_drag_end(self, event):
        """Finaliza el arrastre."""
        self.drag_data = {"items": [], "x": 0, "y": 0}


class PyLoTApp:
    """Aplicación principal PyLoT File Organizer."""
    
    def __init__(self):
        self.logger = Utils.setup_logging()
        self.logger.info("Iniciando PyLoT File Organizer")
        
        self.config = ConfigManager()
        self.file_ops = FileOperations(self.logger)
        
        self.root = tk.Tk()
        self.setup_window()
        self.setup_styles()
        self.setup_ui()
        self.setup_bindings()
        
        # Cargar últimas carpetas
        self.load_last_folders()
    
    def setup_window(self):
        """Configura la ventana principal."""
        self.root.title(f"{APP_NAME} - {AUTHOR}")
        
        width = self.config.get("window_width", 1400)
        height = self.config.get("window_height", 800)
        
        # Centrar ventana
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(800, 600)
        
        colors = self.config.get("colors", DEFAULT_COLORS)
        self.root.configure(bg=colors["bg"])
        
        # Icono (si existe)
        try:
            if os.path.exists("pylot.ico"):
                self.root.iconbitmap("pylot.ico")
        except:
            pass
        
        # Guardar tamaño al cerrar
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def setup_styles(self):
        """Configura los estilos ttk."""
        style = ttk.Style()
        colors = self.config.get("colors", DEFAULT_COLORS)
        
        style.configure("Terminal.TFrame", background=colors["bg"])
        style.configure(
            "Terminal.TButton",
            background=colors["button_bg"],
            foreground=colors["button_fg"]
        )
    
    def setup_ui(self):
        """Configura la interfaz de usuario."""
        colors = self.config.get("colors", DEFAULT_COLORS)
        font_family = self.config.get("font_family", "Consolas")
        font_size = self.config.get("font_size", 10)
        
        # Frame principal
        main_frame = tk.Frame(self.root, bg=colors["bg"])
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Header con logo ASCII
        header_frame = tk.Frame(main_frame, bg=colors["bg"])
        header_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.logo_label = tk.Label(
            header_frame,
            text=ASCII_LOGO,
            font=(font_family, 7),
            fg=colors["accent1"],
            bg=colors["bg"],
            justify=tk.LEFT
        )
        self.logo_label.pack()
        
        author_label = tk.Label(
            header_frame,
            text=f">>> {AUTHOR} <<< | v{VERSION}",
            font=(font_family, 10, "bold"),
            fg=colors["accent2"],
            bg=colors["bg"]
        )
        author_label.pack()
        
        # Frame de paneles
        panels_frame = tk.Frame(main_frame, bg=colors["bg"])
        panels_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Panel izquierdo (origen)
        left_frame = tk.Frame(panels_frame, bg=colors["bg"])
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        self.source_panel = FileListPanel(
            left_frame,
            "Carpeta origen",
            self.file_ops,
            self.config,
            self.update_status
        )
        self.source_panel.pack(fill=tk.BOTH, expand=True)
        
        # Frame central con botones
        center_frame = tk.Frame(panels_frame, bg=colors["bg"], width=100)
        center_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10)
        center_frame.pack_propagate(False)
        
        # Espaciador
        tk.Label(center_frame, text="", bg=colors["bg"]).pack(expand=True)
        
        # Botones de transferencia
        transfer_buttons = [
            ("Mover →", self.move_right),
            ("← Mover", self.move_left),
            ("Copiar →", self.copy_right),
            ("← Copiar", self.copy_left),
        ]
        
        for text, command in transfer_buttons:
            btn = tk.Button(
                center_frame,
                text=text,
                font=(font_family, font_size),
                fg=colors["button_fg"],
                bg=colors["button_bg"],
                activeforeground=colors["fg"],
                activebackground=colors["selection_bg"],
                relief=tk.FLAT,
                cursor="hand2",
                width=12,
                command=command
            )
            btn.pack(pady=5)
        
        # Espaciador
        tk.Label(center_frame, text="", bg=colors["bg"]).pack(expand=True)
        
        # Panel derecho (destino)
        right_frame = tk.Frame(panels_frame, bg=colors["bg"])
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        self.dest_panel = FileListPanel(
            right_frame,
            "Carpeta destino",
            self.file_ops,
            self.config,
            self.update_status
        )
        self.dest_panel.pack(fill=tk.BOTH, expand=True)
        
        # Barra de estado
        self.status_frame = tk.Frame(main_frame, bg=colors["button_bg"])
        self.status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        self.status_left = tk.Label(
            self.status_frame,
            text="$ Listo",
            font=(font_family, font_size),
            fg=colors["fg"],
            bg=colors["button_bg"],
            anchor="w"
        )
        self.status_left.pack(side=tk.LEFT, padx=10, pady=5)
        
        self.status_right = tk.Label(
            self.status_frame,
            text="F5: Actualizar | Ctrl+F: Buscar | Del: Eliminar",
            font=(font_family, font_size - 1),
            fg=colors["accent3"],
            bg=colors["button_bg"],
            anchor="e"
        )
        self.status_right.pack(side=tk.RIGHT, padx=10, pady=5)
    
    def setup_bindings(self):
        """Configura los atajos de teclado globales."""
        self.root.bind('<F5>', self.refresh_all)
        self.root.bind('<Control-f>', self.focus_search)
        self.root.bind('<Control-F>', self.focus_search)
    
    def load_last_folders(self):
        """Carga las últimas carpetas usadas."""
        source = self.config.get("last_source_folder")
        dest = self.config.get("last_dest_folder")
        
        if source and os.path.exists(source):
            self.source_panel.set_path(source)
        
        if dest and os.path.exists(dest):
            self.dest_panel.set_path(dest)
    
    def save_current_folders(self):
        """Guarda las carpetas actuales."""
        if self.source_panel.current_path:
            self.config.set("last_source_folder", self.source_panel.current_path)
        if self.dest_panel.current_path:
            self.config.set("last_dest_folder", self.dest_panel.current_path)
    
    def update_status(self, message: str):
        """Actualiza la barra de estado."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.status_left.config(text=f"$ [{timestamp}] {message}")
    
    def transfer_files(self, from_panel: FileListPanel, to_panel: FileListPanel, 
                       operation: str):
        """Transfiere archivos entre paneles."""
        source_paths = from_panel.get_selected_paths()
        dest_dir = to_panel.current_path
        
        if not source_paths:
            messagebox.showinfo("Información", "No hay elementos seleccionados.")
            return
        
        if not dest_dir:
            messagebox.showinfo("Información", "Seleccione una carpeta de destino.")
            return
        
        count = len(source_paths)
        op_text = "mover" if operation == "move" else "copiar"
        
        msg = f"¿Desea {op_text} {count} elemento(s) a:\n{dest_dir}?"
        if not messagebox.askyesno(f"Confirmar {op_text}", msg):
            return
        
        errors = []
        success_count = 0
        
        for path in source_paths:
            filename = os.path.basename(path)
            dest_path = os.path.join(dest_dir, filename)
            
            # Verificar si existe
            overwrite = False
            if os.path.exists(dest_path):
                resp = messagebox.askyesnocancel(
                    "Archivo existente",
                    f"El archivo '{filename}' ya existe en el destino.\n"
                    "¿Desea sobrescribirlo?"
                )
                if resp is None:  # Cancel
                    continue
                overwrite = resp
            
            if operation == "move":
                success, message = self.file_ops.move_file(path, dest_dir, overwrite)
            else:
                success, message = self.file_ops.copy_file(path, dest_dir, overwrite)
            
            if success:
                success_count += 1
            else:
                errors.append(message)
        
        # Refrescar ambos paneles
        from_panel.refresh()
        to_panel.refresh()
        
        if errors:
            messagebox.showerror("Errores", "\n".join(errors[:10]))  # Mostrar máx 10
        
        op_past = "movidos" if operation == "move" else "copiados"
        self.update_status(f"{success_count} elemento(s) {op_past}")
    
    def move_right(self):
        """Mueve archivos del panel izquierdo al derecho."""
        self.transfer_files(self.source_panel, self.dest_panel, "move")
    
    def move_left(self):
        """Mueve archivos del panel derecho al izquierdo."""
        self.transfer_files(self.dest_panel, self.source_panel, "move")
    
    def copy_right(self):
        """Copia archivos del panel izquierdo al derecho."""
        self.transfer_files(self.source_panel, self.dest_panel, "copy")
    
    def copy_left(self):
        """Copia archivos del panel derecho al izquierdo."""
        self.transfer_files(self.dest_panel, self.source_panel, "copy")
    
    def refresh_all(self, event=None):
        """Refresca ambos paneles."""
        self.source_panel.refresh()
        self.dest_panel.refresh()
        self.update_status("Paneles actualizados")
    
    def focus_search(self, event=None):
        """Enfoca el campo de búsqueda del panel activo."""
        # Por defecto, enfocar el panel izquierdo
        self.source_panel.search_entry.focus_set()
        return "break"
    
    def on_close(self):
        """Maneja el cierre de la aplicación."""
        # Guardar configuración
        self.config.set("window_width", self.root.winfo_width())
        self.config.set("window_height", self.root.winfo_height())
        self.save_current_folders()
        
        self.logger.info("Cerrando PyLoT File Organizer")
        self.root.destroy()
    
    def run(self):
        """Ejecuta la aplicación."""
        self.root.mainloop()


if __name__ == "__main__":
    app = PyLoTApp()
    app.run()