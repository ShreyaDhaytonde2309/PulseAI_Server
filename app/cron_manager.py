import shutil
import sys
from pathlib import Path

from crontab import CronTab

from app.config import CRON_INTERVAL_MINUTES

SERVER_DIR = Path(__file__).resolve().parent.parent
STDERR_LOG = SERVER_DIR / "cron_stderr.log"
COMMENT = "feedback-project:process-pending-reviews"

USAGE = """Usage (from the Server/ directory):
    uv run python -m app.cron_manager install [--interval-minutes N]
    uv run python -m app.cron_manager uninstall
    uv run python -m app.cron_manager status"""


def _uv_bin() -> str:
    uv_bin = shutil.which("uv")
    if not uv_bin:
        raise RuntimeError("uv binary not found on PATH.")
    return uv_bin


def _job_command() -> str:
    return (
        f"cd {SERVER_DIR} && {_uv_bin()} run python -m app.review_processor "
        f"2>> {STDERR_LOG}"
    )


def _apply_schedule(job, interval_minutes: int) -> None:
    if interval_minutes < 60:
        job.minute.every(interval_minutes)
    elif interval_minutes % 60 == 0:
        job.minute.on(0)
        job.hour.every(interval_minutes // 60)
    else:
        raise ValueError(
            f"interval_minutes={interval_minutes} isn't supported - use a value "
            "under 60, or a multiple of 60 for hour-based schedules."
        )


def install(interval_minutes: int = CRON_INTERVAL_MINUTES) -> None:
    cron = CronTab(user=True)
    cron.remove_all(comment=COMMENT)

    job = cron.new(command=_job_command(), comment=COMMENT)
    _apply_schedule(job, interval_minutes)
    cron.write()

    print(f"Installed - runs every {interval_minutes} minute(s):")
    print(f"  {job}")
    print()
    print(f"Logs: {SERVER_DIR / 'cron.log'} (rotated automatically)")
    print(f"Startup failures only: {STDERR_LOG}")


def uninstall() -> None:
    cron = CronTab(user=True)
    removed = cron.remove_all(comment=COMMENT)
    cron.write()

    if removed:
        print("Removed the pending-reviews cron job.")
    else:
        print("No matching cron job found - nothing to remove.")


def status() -> None:
    cron = CronTab(user=True)
    jobs = list(cron.find_comment(COMMENT))

    print("=== Crontab entry ===")
    if jobs:
        for job in jobs:
            print(f"  {job}")
    else:
        print("  Not installed. Run: uv run python -m app.cron_manager install")

    print()
    log_file = SERVER_DIR / "cron.log"
    print(f"=== Last 20 log lines ({log_file}) ===")
    if log_file.exists():
        lines = log_file.read_text().splitlines()
        for line in lines[-20:]:
            print(f"  {line}")
    else:
        print("  (no log file yet - the job hasn't run)")


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in {"install", "uninstall", "status"}:
        print(USAGE)
        sys.exit(1)

    command = sys.argv[1]

    if command == "install":
        interval = CRON_INTERVAL_MINUTES
        if "--interval-minutes" in sys.argv:
            interval = int(sys.argv[sys.argv.index("--interval-minutes") + 1])
        install(interval)
    elif command == "uninstall":
        uninstall()
    else:
        status()


if __name__ == "__main__":
    main()
