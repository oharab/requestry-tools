"""Exports data to a formatted Excel file."""

import pandas as pd
from typing import List
from .models import ChildRecord
import datetime


class ExcelExporter:
    """Exports a list of child records to an Excel file."""

    @staticmethod
    def export_child_records(records: List[ChildRecord], filename: str) -> None:
        """
        Exports a list of child records to a formatted Excel file.

        Args:
            records: A list of ChildRecord objects to export.
            filename: The name of the Excel file to create.
        """
        if not records:
            return

        df = pd.DataFrame([record.__dict__ for record in records])
        
        # Use event_date for sheet naming, group records with no date under "None"
        grouped = df.groupby('event_date', dropna=False)

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"requestry_bookings_{timestamp}.xlsx"

        with pd.ExcelWriter(output_filename, engine='openpyxl') as writer:
            for event_date, group in grouped:
                sheet_name = str(event_date).replace("/", "-")[:31]
                group.to_excel(writer, sheet_name=sheet_name, index=False)
                
                # Auto-fit columns
                worksheet = writer.sheets[sheet_name]
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(cell.value)
                        except:
                            pass
                    adjusted_width = (max_length + 2)
                    worksheet.column_dimensions[column_letter].width = adjusted_width 