from __future__ import annotations

import os
from dataclasses import dataclass


class ReportStatus:
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"


@dataclass
class ReportJob:
    id: str
    status: str
    progress: int
    report_type: str
    start_date: str
    end_date: str
    output_path: str | None
    error_message: str | None

    @property
    def export_format(self) -> str:
        if self.output_path:
            _, ext = os.path.splitext(self.output_path)
            if ext:
                return ext[1:].lower()
        return (self.report_type or "html").lower()
