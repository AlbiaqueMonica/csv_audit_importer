# main.py


"""
CES_AUDIT_IMPORTER
Aplicación gráfica para importar archivos CSV a SQLite.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import threading
import queue

from config import (
    DEFAULT_DB_NAME,
    build_database_path
)

from database import (
    connect_database,
    close_database
)

from importer import process_csv_directory

from logger import setup_logger


# --------------------------------------------------
# CONFIGURACIÓN DE LA APLICACIÓN
# --------------------------------------------------

APP_TITLE = "CES AUDIT IMPORTER"
WINDOW_SIZE = "950x650"


# --------------------------------------------------
# APLICACIÓN PRINCIPAL
# --------------------------------------------------

class CESImporterApp:

    def __init__(self, root):

        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(800, 550)

        self.logger = setup_logger()
        self.result_queue = queue.Queue()

        self.source_directory = tk.StringVar()
        self.destination_directory = tk.StringVar()
        self.database_name = tk.StringVar(
            value=DEFAULT_DB_NAME
        )

        self.create_interface()

    # --------------------------------------------------
    # CONSTRUCCIÓN DE LA INTERFAZ
    # --------------------------------------------------

    def create_interface(self):

        main_frame = ttk.Frame(self.root, padding=15)
        main_frame.pack(fill="both", expand=True)

        # Título.
        title = ttk.Label(
            main_frame,
            text="CES AUDIT IMPORTER",
            font=("Arial", 18, "bold")
        )
        title.pack(anchor="w", pady=(0, 15))

        subtitle = ttk.Label(
            main_frame,
            text="Importación masiva de archivos CSV a SQLite"
        )
        subtitle.pack(anchor="w", pady=(0, 20))

        # ------------------------------------------
        # CARPETA DE ORIGEN
        # ------------------------------------------

        source_frame = ttk.LabelFrame(
            main_frame,
            text="Carpeta de origen - Archivos CSV",
            padding=10
        )
        source_frame.pack(fill="x", pady=5)

        ttk.Entry(
            source_frame,
            textvariable=self.source_directory
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))

        ttk.Button(
            source_frame,
            text="Examinar...",
            command=self.select_source_directory
        ).pack(side="right")

        # ------------------------------------------
        # CARPETA DE DESTINO
        # ------------------------------------------

        destination_frame = ttk.LabelFrame(
            main_frame,
            text="Carpeta de destino - Base SQLite",
            padding=10
        )
        destination_frame.pack(fill="x", pady=5)

        ttk.Entry(
            destination_frame,
            textvariable=self.destination_directory
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))

        ttk.Button(
            destination_frame,
            text="Examinar...",
            command=self.select_destination_directory
        ).pack(side="right")

        # ------------------------------------------
        # NOMBRE DE BASE DE DATOS
        # ------------------------------------------

        database_frame = ttk.LabelFrame(
            main_frame,
            text="Nombre de la base de datos",
            padding=10
        )
        database_frame.pack(fill="x", pady=5)

        ttk.Entry(
            database_frame,
            textvariable=self.database_name,
            width=40
        ).pack(side="left")

        ttk.Label(
            database_frame,
            text="La extensión .db se agrega automáticamente."
        ).pack(side="left", padx=10)

        # ------------------------------------------
        # BOTÓN DE IMPORTACIÓN
        # ------------------------------------------

        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill="x", pady=15)

        self.start_button = ttk.Button(
            action_frame,
            text="Iniciar importación",
            command=self.start_import
        )
        self.start_button.pack(side="left")

        self.progress = ttk.Progressbar(
            action_frame,
            mode="indeterminate",
            length=220
        )
        self.progress.pack(side="left", padx=15)

        # ------------------------------------------
        # RESULTADOS
        # ------------------------------------------

        results_frame = ttk.LabelFrame(
            main_frame,
            text="Resultados de importación",
            padding=10
        )
        results_frame.pack(fill="both", expand=True, pady=5)

        columns = (
            "file_name",
            "table_name",
            "record_count",
            "status"
        )

        self.results_table = ttk.Treeview(
            results_frame,
            columns=columns,
            show="headings"
        )

        self.results_table.heading(
            "file_name",
            text="Archivo"
        )

        self.results_table.heading(
            "table_name",
            text="Tabla"
        )

        self.results_table.heading(
            "record_count",
            text="Registros"
        )

        self.results_table.heading(
            "status",
            text="Estado"
        )

        self.results_table.column(
            "file_name",
            width=320
        )

        self.results_table.column(
            "table_name",
            width=220
        )

        self.results_table.column(
            "record_count",
            width=100,
            anchor="center"
        )

        self.results_table.column(
            "status",
            width=100,
            anchor="center"
        )

        scrollbar = ttk.Scrollbar(
            results_frame,
            orient="vertical",
            command=self.results_table.yview
        )

        self.results_table.configure(
            yscrollcommand=scrollbar.set
        )

        self.results_table.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(side="right", fill="y")

        # Colores según estado.
        self.results_table.tag_configure(
            "OK",
            foreground="green"
        )

        self.results_table.tag_configure(
            "ERROR",
            foreground="red"
        )

        self.results_table.tag_configure(
            "SKIPPED",
            foreground="gray"
        )

        # ------------------------------------------
        # BARRA DE ESTADO
        # ------------------------------------------

        self.status_label = ttk.Label(
            main_frame,
            text="Listo para iniciar.",
            relief="sunken",
            anchor="w"
        )
        self.status_label.pack(fill="x", pady=(10, 0))

    # --------------------------------------------------
    # SELECCIÓN DE CARPETAS
    # --------------------------------------------------

    def select_source_directory(self):

        directory = filedialog.askdirectory(
            title="Seleccionar carpeta de archivos CSV"
        )

        if directory:
            self.source_directory.set(directory)

    def select_destination_directory(self):

        directory = filedialog.askdirectory(
            title="Seleccionar carpeta de destino"
        )

        if directory:
            self.destination_directory.set(directory)

    # --------------------------------------------------
    # INICIO DE IMPORTACIÓN
    # --------------------------------------------------

    def start_import(self):

        source = self.source_directory.get().strip()
        destination = self.destination_directory.get().strip()
        db_name = self.database_name.get().strip()

        # Validar carpeta de origen.
        if not source:
            messagebox.showwarning(
                "Validación",
                "Seleccioná la carpeta de origen."
            )
            return

        # Validar carpeta de destino.
        if not destination:
            messagebox.showwarning(
                "Validación",
                "Seleccioná la carpeta de destino."
            )
            return

        # Validar nombre de base.
        try:
            database_path = build_database_path(
                destination,
                db_name
            )

        except ValueError as error:
            messagebox.showerror(
                "Nombre de base inválido",
                str(error)
            )
            return

        # Confirmar operación.
        confirmation = messagebox.askyesno(
            "Confirmar importación",
            f"Se procesarán los archivos de:\n\n"
            f"{source}\n\n"
            f"La base de datos será:\n\n"
            f"{database_path}\n\n"
            f"¿Deseás continuar?"
        )

        if not confirmation:
            return

        # Limpiar resultados anteriores.
        for item in self.results_table.get_children():
            self.results_table.delete(item)

        self.start_button.config(state="disabled")
        self.progress.start(10)

        self.status_label.config(
            text="Procesando archivos CSV..."
        )

        self.logger.info("Inicio de importación desde la interfaz.")

        # Ejecutar en un hilo separado para no congelar la ventana.
        worker = threading.Thread(
            target=self.run_import,
            args=(source, database_path),
            daemon=True
        )

        worker.start()

        self.root.after(100, self.check_import_result)

    # --------------------------------------------------
    # PROCESAMIENTO EN SEGUNDO PLANO
    # --------------------------------------------------

    def run_import(self, source, database_path):

        connection = None

        try:

            connection = connect_database(database_path)

            summary = process_csv_directory(
                source,
                connection
            )

            self.result_queue.put(
                ("success", summary)
            )

        except Exception as error:

            self.logger.exception(
                f"Error general de importación: {error}"
            )

            self.result_queue.put(
                ("error", str(error))
            )

        finally:

            if connection:
                close_database(connection)

    # --------------------------------------------------
    # RECEPCIÓN DE RESULTADOS
    # --------------------------------------------------

    def check_import_result(self):

        try:
            result_type, result_data = self.result_queue.get_nowait()

        except queue.Empty:
            self.root.after(100, self.check_import_result)
            return

        self.progress.stop()
        self.start_button.config(state="normal")

        if result_type == "error":

            self.status_label.config(
                text="La importación terminó con un error general."
            )

            messagebox.showerror(
                "Error de importación",
                result_data
            )

            return

        summary = result_data

        # Mostrar archivos procesados.
        for item in summary["results"]:

            self.results_table.insert(
                "",
                "end",
                values=(
                    item["file_name"],
                    item["table_name"],
                    item["record_count"],
                    item["status"]
                ),
                tags=(item["status"],)
            )

        # Mostrar archivos rechazados.
        for item in summary["rejected_files"]:

            self.results_table.insert(
                "",
                "end",
                values=(
                    item["file_name"],
                    "-",
                    0,
                    "RECHAZADO"
                )
            )

        # Resumen final.
        summary_text = (
            f"Importación finalizada.\n\n"
            f"Seleccionados: {summary['selected_count']}\n"
            f"Rechazados: {summary['rejected_count']}\n"
            f"OK: {summary['ok_count']}\n"
            f"ERROR: {summary['error_count']}\n"
            f"SKIPPED: {summary['skipped_count']}"
        )

        self.status_label.config(
            text=(
                f"Finalizado | OK: {summary['ok_count']} | "
                f"ERROR: {summary['error_count']} | "
                f"SKIPPED: {summary['skipped_count']} | "
                f"Rechazados: {summary['rejected_count']}"
            )
        )

        messagebox.showinfo(
            "Resultado de importación",
            summary_text
        )


# --------------------------------------------------
# INICIO DE LA APLICACIÓN
# --------------------------------------------------

if __name__ == "__main__":

    root = tk.Tk()

    app = CESImporterApp(root)

    root.mainloop()
