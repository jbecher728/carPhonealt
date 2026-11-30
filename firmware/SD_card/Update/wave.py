#VERSION: 4
#DATE: 2026-11-04

import builtins
import struct
from chunk import Chunk

class Error(Exception):
    pass

WAVE_FORMAT_PCM = 0x0001

class Wave_read:
    def __init__(self, f):
        self._i_opened_the_file = None
        if isinstance(f, str):
            f = builtins.open(f, 'rb')
            self._i_opened_the_file = f
        self._initfp(f)

    # context manager convenience
    def __enter__(self): return self
    def __exit__(self, *args): self.close()

    def _initfp(self, fileobj):
        # Top-level RIFF/WAVE
        self._file = Chunk(fileobj, bigendian=0)
        if self._file.getname() != b'RIFF':
            raise Error('file does not start with RIFF id')
        if self._file.read(4) != b'WAVE':
            raise Error('not a WAVE file')

        self._data_chunk = None
        self._soundpos = 0
        self._framesize = 0

        fmt_read = False
        # Scan chunks until we find 'fmt ' and 'data'
        while True:
            try:
                c = Chunk(self._file, bigendian=0)
            except EOFError:
                break
            name = c.getname()
            if name == b'fmt ':
                self._read_fmt(c)
                fmt_read = True
            elif name == b'data':
                if not fmt_read:
                    raise Error('data chunk before fmt chunk')
                self._data_chunk = c
                # total frames in data
                self._nframes = c.chunksize // self._framesize
                break
            c.skip()

        if not fmt_read or self._data_chunk is None:
            raise Error('fmt chunk and/or data chunk missing')

    def _read_fmt(self, chunk):
        # PCM fmt chunk: wFormatTag(2), nChannels(2), nSamplesPerSec(4),
        # nAvgBytesPerSec(4), nBlockAlign(2), wBitsPerSample(2)
        wFormatTag, self._nchannels, self._framerate, _, _ = struct.unpack(
            '<HHLLH', chunk.read(14)
        )
        if wFormatTag != WAVE_FORMAT_PCM:
            raise Error('unsupported format (only PCM)')
        bits = struct.unpack('<H', chunk.read(2))[0]
        self._sampwidth = (bits + 7) // 8  # bytes per sample
        self._framesize = self._nchannels * self._sampwidth

    # --- getters used by your code ---
    def getframerate(self): return self._framerate
    def getsampwidth(self): return self._sampwidth
    def getnchannels(self): return self._nchannels
    def getnframes(self):   return self._nframes

    # --- core I/O ---
    def readframes(self, nframes):
        if nframes <= 0:
            return b''
        # Seek to correct byte offset from start of data
        # (first call: already at start)
        if self._soundpos:
            self._data_chunk.seek(self._soundpos * self._framesize, 0)
        data = self._data_chunk.read(nframes * self._framesize)
        # advance frame cursor by what we actually got
        self._soundpos += len(data) // self._framesize
        return data

    def readinto(self, buf, nframes):
        size = nframes * self._framesize
        if size < len(buf):
            buf = memoryview(buf)[:size]
        n = self._data_chunk.readinto(buf)
        self._soundpos += n // self._framesize
        return n

    def close(self):
        if self._i_opened_the_file:
            try:
                self._i_opened_the_file.close()
            finally:
                self._i_opened_the_file = None
        self._file = None
        self._data_chunk = None

# API entry point your code calls: wave.open(filename, 'rb')
def open(f, mode=None):
    # Only read modes supported (your code only uses 'rb')
    if mode is None:
        mode = getattr(f, 'mode', 'rb') if hasattr(f, 'mode') else 'rb'
    if mode not in ('r', 'rb'):
        raise Error("minimal wave.py supports read-only ('r' or 'rb')")
    return Wave_read(f)

# alias kept for compatibility
openfp = open