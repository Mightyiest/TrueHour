import os
import sys
from datetime import datetime, timedelta

from report import generate_session_report_html


def test_generate_session_report_html_template(tmp_path):
    """Verify HTML session report template renders cleanly cross-platform."""
    now = datetime.now()
    mock_report = {
        "session_name": "Sprint 4 Deep Work & UI Design",
        "date": "May 27, 2026",
        "date_display": "May 27, 2026",
        "start": "09:15 AM",
        "start_display": "09:15 AM",
        "end": "05:45 PM",
        "end_display": "05:45 PM",
        "total_seconds": 30600,
        "counted_seconds": 24312,
        "total_formatted": "8h 30m 00s",
        "counted_formatted": "6h 45m 12s",
        "project_breakdown": [
            {"project": "Development", "formatted": "4h 15m 00s", "percent": 62.9, "color": "#4F46E5"},
            {"project": "Design", "formatted": "1h 45m 12s", "percent": 25.9, "color": "#EC4899"},
            {"project": "Documentation", "formatted": "0h 45m 00s", "percent": 11.2, "color": "#F59E0B"},
        ],
        "apps": [
            {"name": "VS Code", "tag": "Development", "formatted": "4h 15m 00s", "percent": 50.0},
            {"name": "Terminal", "tag": "Development", "formatted": "1h 30m 00s", "percent": 20.0},
            {"name": "Notes", "tag": "Documentation", "formatted": "0h 45m 00s", "percent": 8.8},
            {"name": "Files", "tag": "Unassigned", "formatted": "1h 44m 48s", "percent": 21.2},
        ],
        "app_exe_paths": {
            "VS Code": sys.executable,
            "Terminal": sys.executable,
            "Notes": sys.executable,
            "Files": sys.executable,
        },
        "timeline": [
            {"start": now - timedelta(hours=8), "end": now - timedelta(hours=4), "app": "VS Code"},
            {"start": now - timedelta(hours=4), "end": now - timedelta(hours=2), "app": "Terminal"},
            {"start": now - timedelta(hours=2), "end": now - timedelta(hours=1), "app": "Notes"},
            {"start": now - timedelta(hours=1), "end": now, "app": "Files"},
        ],
    }

    html_output = generate_session_report_html(
        mock_report, hourly_rate=45.0, currency_symbol="$"
    )
    assert html_output
    assert "Sprint 4 Deep Work &amp; UI Design" in html_output or "Sprint 4 Deep Work" in html_output
    assert "VS Code" in html_output

    output_path = tmp_path / "sample_report.html"
    output_path.write_text(html_output, encoding="utf-8")
    assert output_path.exists()
    assert output_path.stat().st_size > 0
