"""Read selected members of a public dataset ZIP over HTTP ranges."""

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from io import RawIOBase
import os
import struct
from threading import local
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib


LOCAL_HEADER = struct.Struct("<4s22xHH")
WORKERS = 24


class RangeFile(RawIOBase):
    def __init__(self, download):
        super().__init__()
        # Kaggle answers 404 to the default Python-urllib User-Agent.
        headers = {"Range": "bytes=-65536", "User-Agent": "Academic dataset downloader"}
        with urlopen(Request(download, headers=headers), timeout=30) as response:
            extent = response.headers.get("Content-Range", "")
            if response.status != 206 or not extent.startswith("bytes "):
                raise OSError("The server did not provide a seekable dataset ZIP.")
            location = urlsplit(response.url)
            self.host = location.netloc
            self.resource = location.path + ("?" + location.query if location.query else "")
            self.connection = HTTPSConnection if location.scheme == "https" else HTTPConnection
            self.size = int(extent.rsplit("/", 1)[1])
            self.tail = response.read()
        self.position = 0
        self.connections = local()

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=os.SEEK_SET):
        position = (0, self.position, self.size)[whence] + offset
        if position < 0:
            raise OSError("Cannot seek before the start of the dataset ZIP.")
        self.position = position
        return self.position

    def read(self, count=-1):
        end = self.size if count < 0 else min(self.size, self.position + count)
        data = self.fetch(self.position, end)
        self.position += len(data)
        return data

    def fetch(self, start, end):
        if end <= start:
            return b""
        tail_start = self.size - len(self.tail)
        if start >= tail_start:
            return self.tail[start - tail_start:end - tail_start]
        headers = {"Range": f"bytes={start}-{end - 1}"}
        expected = f"bytes {start}-{end - 1}/{self.size}"
        if not hasattr(self.connections, "client"):
            self.connections.client = self.connection(self.host, timeout=45)
        client = self.connections.client
        for attempt in range(3):
            try:
                client.request("GET", self.resource, headers=headers)
                response = client.getresponse()
                if response.status != 206 or response.getheader("Content-Range") != expected:
                    raise OSError("The server returned an unexpected ZIP byte range.")
                data = response.read()
                if len(data) == end - start:
                    return data
            except (OSError, HTTPException):
                client.close()
            time.sleep(0.5 * (attempt + 1))
        raise OSError(f"Could not read dataset ZIP bytes {start} through {end - 1}.")


def decode_member(info, data, offset):
    magic, name_length, extra_length = LOCAL_HEADER.unpack_from(data, offset)
    if magic != b"PK\x03\x04":
        raise BadZipFile(f"Invalid header for {info.filename}")
    start = offset + LOCAL_HEADER.size + name_length + extra_length
    payload = data[start:start + info.compress_size]
    if info.compress_type == ZIP_DEFLATED:
        payload = zlib.decompress(payload, -zlib.MAX_WBITS)
    elif info.compress_type != ZIP_STORED:
        raise BadZipFile(f"Unsupported compression for {info.filename}")
    if len(payload) != info.file_size or zlib.crc32(payload) != info.CRC:
        raise BadZipFile(f"Corrupt dataset member {info.filename}")
    return payload


class KaggleZip:
    def __init__(self, download):
        self.remote = RangeFile(download)
        self.archive = ZipFile(self.remote)
        self.members = sorted(self.archive.infolist(), key=lambda member: member.header_offset)
        offsets = [member.header_offset for member in self.members]
        self.member_end = dict(zip(offsets, offsets[1:] + [self.archive.start_dir]))

    def read_many(self, members, label):
        groups = []
        for key, member in sorted(members.items(), key=lambda pair: pair[1].header_offset):
            end = self.member_end[member.header_offset]
            if groups and member.header_offset - groups[-1][1] <= 4096 and end - groups[-1][0] <= 2**21:
                start, _, entries = groups[-1]
                entries.append((key, member))
                groups[-1] = (start, end, entries)
            else:
                groups.append((member.header_offset, end, [(key, member)]))
        print(f"{label}: {len(members)} files in {len(groups)} byte ranges", flush=True)

        def fetch(group):
            start, end, entries = group
            data = self.remote.fetch(start, end)
            return [(key, decode_member(member, data, member.header_offset - start)) for key, member in entries]

        done = 0
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for offset in range(0, len(groups), WORKERS * 4):
                for batch in pool.map(fetch, groups[offset:offset + WORKERS * 4]):
                    yield from batch
                    done += len(batch)
                if offset == 0 or offset // (WORKERS * 4) % 5 == 0 or done == len(members):
                    print(f"{label}: {done}/{len(members)} files read", flush=True)
