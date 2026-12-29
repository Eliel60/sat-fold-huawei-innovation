"""Download only the small MmCows sensor files (about 80 MB) instead of the 18 GB zip.

    python -m ai.mmcows_download list                 # what the zip holds, by folder
    python -m ai.mmcows_download get C:\\datasets\\mmcows   # the files ai/mmcows.py needs

The zip is read over HTTP range requests: its table of contents, then only the chosen files.
Keep the data OUTSIDE the repository (licence CC BY-NC-SA 4.0, see ai/mmcows.py).
"""
import io
import sys
import zipfile
from pathlib import Path

import requests

NEEDED = ("sensor_data/main_data/cbt/", "sensor_data/main_data/uwb/",
          "sensor_data/sub_data/health_records/")
URL = "https://huggingface.co/datasets/neis-lab/mmcows/resolve/main/sensor_data.zip"


class HttpFile(io.RawIOBase):
    def __init__(self, url):
        self.s = requests.Session()
        r = self.s.head(url, allow_redirects=True, timeout=30)
        r.raise_for_status()
        self.url = r.url
        self.size = int(r.headers["Content-Length"])
        self.pos = 0
        self.fetched = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def tell(self):
        return self.pos

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        n = min(n, 8 * 1024 * 1024)
        r = self.s.get(self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"}, timeout=120)
        r.raise_for_status()
        data = r.content
        b[: len(data)] = data
        self.pos += len(data)
        self.fetched += len(data)
        return len(data)


def open_zip():
    f = HttpFile(URL)
    return f, zipfile.ZipFile(io.BufferedReader(f, buffer_size=1024 * 1024))


def main():
    f, z = open_zip()
    if sys.argv[1] == "list":
        totals = {}
        for i in z.infolist():
            parts = i.filename.split("/")
            key = "/".join(parts[:3])
            c, u, n = totals.get(key, (0, 0, 0))
            totals[key] = (c + i.compress_size, u + i.file_size, n + 1)
        for k, (c, u, n) in sorted(totals.items()):
            print(f"{c / 1e6:10.1f} MB zipped {u / 1e6:10.1f} MB  {n:5d} files  {k}")
        examples = [i.filename for i in z.infolist() if not i.is_dir()][:40]
        print("\n".join(examples))
    else:
        out = Path(sys.argv[2])
        prefixes = sys.argv[3:] or list(NEEDED)
        for i in z.infolist():
            if i.is_dir() or not any(i.filename.startswith(p) for p in prefixes):
                continue
            if ".." in Path(i.filename).parts or Path(i.filename).is_absolute():
                continue
            target = out / i.filename
            if target.exists() and target.stat().st_size == i.file_size:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(i) as src, open(target, "wb") as dst:
                while chunk := src.read(1024 * 1024):
                    dst.write(chunk)
            print(f"{i.filename} {i.file_size / 1e6:.1f} MB", flush=True)
    print(f"downloaded {f.fetched / 1e6:.1f} MB", file=sys.stderr)


if __name__ == "__main__":
    main()
