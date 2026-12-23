"""Read-only operational measurements of this worker and staging data volume.

No hostnames, paths, process identifiers, command lines, environment variables,
network traffic, user data or external telemetry. Missing values remain None.
"""
import os
from pathlib import Path
import shutil
import sys
import threading
try:
    import resource
except ImportError:  # Windows local development
    resource = None


def _nonnegative(value):
    return value if isinstance(value, (int, float)) and value >= 0 else None


def snapshot(data_directory: Path):
    result = {"worker_user_cpu_seconds":None,"worker_system_cpu_seconds":None,
              "worker_peak_rss_bytes":None,"worker_current_rss_bytes":None,
              "worker_python_threads":threading.active_count(),"worker_open_fd_count":None,
              "data_volume_total_bytes":None,"data_volume_available_bytes":None}
    if resource is not None:
        try:
            usage=resource.getrusage(resource.RUSAGE_SELF)
            result["worker_user_cpu_seconds"]=round(usage.ru_utime,3) if usage.ru_utime>=0 else None
            result["worker_system_cpu_seconds"]=round(usage.ru_stime,3) if usage.ru_stime>=0 else None
            multiplier=1024 if sys.platform.startswith("linux") else 1 if sys.platform=="darwin" else None
            if multiplier and usage.ru_maxrss>=0:
                result["worker_peak_rss_bytes"]=int(usage.ru_maxrss)*multiplier
        except (OSError,ValueError,AttributeError,OverflowError):
            pass
    if sys.platform.startswith("linux"):
        # Only this process's numeric statm values and descriptor count.
        try:
            with open("/proc/self/statm","r",encoding="ascii") as f:fields=f.read(256).split()
            rss_pages=int(fields[1]);page_size=os.sysconf("SC_PAGE_SIZE")
            if rss_pages>=0 and page_size>0:
                result["worker_current_rss_bytes"]=rss_pages*page_size
        except (OSError,ValueError,IndexError,OverflowError):
            pass
        try:
            with os.scandir("/proc/self/fd") as entries:
                result["worker_open_fd_count"]=sum(1 for _ in entries)
        except OSError:
            pass
    try:
        # Read-only capacity of the mounted filesystem containing the configured
        # resource data directory. No path, contents or other volume is returned.
        usage=shutil.disk_usage(data_directory)
        result["data_volume_total_bytes"]=_nonnegative(usage.total)
        result["data_volume_available_bytes"]=_nonnegative(usage.free)
    except (OSError,ValueError,TypeError):
        pass
    return result
