"""End-to-end test with Linux pseudo-terminals. No USB device required."""
import binascii
import os
from pathlib import Path
import pty
import subprocess as sp
import sys
import tempfile
import time

bridge, station = sys.argv[1:3]


def wire(data):
    raw = data.encode()
    return raw + b',' + str(binascii.crc_hqx(raw, 65535)).encode() + b'\r\n'


def exercise(role, samples, expected):
    master, slave = pty.openpty()
    cmd = [bridge, role, os.ttyname(slave), '--record', 'capture.stgf']
    p = sp.Popen(cmd, stdout=sp.PIPE, text=True)
    try:
        assert 'distance_mm' in p.stdout.readline()
        os.write(master, b'# ready\nR,0,0,0,2,0\n' + b'x'*120 + b'\n')
        os.write(master, wire('T,7,0,400,0' if role == 'rx' else 'R,7,0,400,2'))
        data = b''.join(map(wire, samples))
        os.write(master, data[:5])
        time.sleep(0.02)
        os.write(master, data[5:])
        for suffix in expected:
            row = p.stdout.readline().strip()
            assert row.endswith(suffix), row
        p.terminate()
        assert p.wait(timeout=3) == 0
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        os.close(master)
        os.close(slave)
    sp.run([station, '--replay', 'capture.stgf', '--output', 'out.csv'], check=True)
    assert len(Path('out.csv').read_text().splitlines()) == len(expected)+1
    assert b'HC-SR04' in Path('capture.stgf').read_bytes()


with tempfile.TemporaryDirectory() as path:
    os.chdir(path)
    exercise('rx', ['R,1,200,5800,2', 'R,1,200,5800,2', 'R,3,600,0,2',
                    'R,4,800,24000,2', 'R,0,12,116,2'],
             ['R,1,200,5800,1000,ok,,', 'R,3,600,0,,timeout,,1',
              'R,4,800,24000,,range,,0', 'R,0,12,116,20,ok,,'])
    exercise('tx', ['T,4294967295,4294967200,580,0', 'T,0,104,580,1'],
             ['T,4294967295,4294967200,580,100,ok,0,', 'T,0,104,580,100,ok,1,0'])
