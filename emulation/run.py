#!/usr/bin/env python3
"""Feed TX/RX UART streams through real STGS executables under Linux."""
import argparse
import contextlib
import csv
import os
from pathlib import Path
import pty
import select
import signal
import subprocess as sp
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def stop(p):
    if p.poll() is None:
        p.send_signal(signal.SIGINT)
        try:
            p.wait(timeout=5)
        except sp.TimeoutExpired:
            p.kill()
            p.wait()
    return p.returncode


class Endpoint:
    def __init__(self, resources, binary, role, output):
        self.role = role
        self.master, slave = pty.openpty()
        resources.callback(os.close, self.master)
        resources.callback(os.close, slave)
        self.log = resources.enter_context((output / (role+'.log')).open('wb'))
        self.csv = resources.enter_context((output / (role+'.csv')).open('wb'))
        cmd = [binary, role, os.ttyname(slave), '--record', output/(role+'.stgf')]
        if role == 'rx':
            cmd.append('--udp')
        self.proc = sp.Popen(cmd, stdout=sp.PIPE, stderr=self.log, bufsize=0)
        resources.callback(stop, self.proc)
        if b'distance_mm' not in self.row():
            raise RuntimeError('No CSV header from stgs_uno')

    def row(self):
        if not select.select([self.proc.stdout], [], [], 4)[0]:
            raise TimeoutError('No response from stgs_uno '+self.role)
        row = self.proc.stdout.readline()
        if not row:
            raise RuntimeError('stgs_uno stopped, inspect '+self.role+'.log')
        self.csv.write(row)
        self.csv.flush()
        return row

    def send(self, raw):
        if os.write(self.master, raw) != len(raw):
            raise OSError('Incomplete PTY write')


def ready(p):
    # Check that our own station holds the UDP socket before starting TX.
    for _ in range(250):
        if p.poll() is not None:
            raise RuntimeError('Station stopped. Inspect station.log and UDP port 9000.')
        sockets = {os.readlink(f) for f in Path(f'/proc/{p.pid}/fd').iterdir() if f.is_socket()}
        for entry in Path('/proc/net/udp').read_text().splitlines()[1:]:
            cols = entry.split()
            if cols[1] == '0100007F:2328' and 'socket:['+cols[9]+']' in sockets:
                return
        time.sleep(.02)
    raise TimeoutError('Station did not bind 127.0.0.1:9000')


def emulator(args, output):
    avr = HERE/'avr'
    if args.source == 'avr':
        tx = avr/'build/satellite/satellite.ino.hex'
        rx = avr/'build/ground/ground.ino.hex'
    else:
        tx, rx = HERE/'wokwi/build/wokwi.ino.hex', '-'
    with (output/'uart.txt').open('wb') as f:
        sp.run(['node', avr/'bench.cjs', tx, rx, args.case, '12'], stdout=f,
               check=True, timeout=90)
    yield from (output/'uart.txt').read_bytes().splitlines()


def live(args, output):
    import serial
    # Serial stream only. Wokwi handles the virtual baud rate.
    url = f'rfc2217://127.0.0.1:{args.port}?ign_set_control&timeout=5'
    with serial.serial_for_url(url, baudrate=115200, timeout=1) as uart, \
            (output/'uart.txt').open('wb') as f:
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            line = uart.read_until(b'\n', 128)
            f.write(line)
            if line.endswith(b'\n'):
                yield line.strip()


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def validate(output, fault):
    tx, rx = (rows(output/(role+'.csv')) for role in ['tx','rx'])
    assert [int(r['seq']) for r in tx] == list(range(12))
    assert [int(r['seq']) for r in rx] == [i for i in range(12) if not fault or i != 3]
    assert [int(r['seq']) for r in tx if r['ack']=='0'] == ([3,5] if fault else [])
    assert [int(r['seq']) for r in rx if r['quality']=='timeout'] == ([7] if fault else [])
    for r in rx:
        i = int(r['seq'])
        assert (r['echo_us'], r['uptime_ms']) == (tx[i]['echo_us'], tx[i]['uptime_ms'])
        assert r['missing'] == ('' if i==0 else '1' if fault and i==4 else '0')
        if not (fault and i==7):
            assert abs(int(r['distance_mm'])-[300,600,1000][i%3]) < 30
    if fault:
        assert (output/'rx.log').read_text().count('rejected serial line') == 1
    assert len(rows(output/'station.csv')) == len(rx)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', choices=['avr','sketch','live'])
    parser.add_argument('out', type=Path, help='New results directory')
    parser.add_argument('--bin', type=Path, default=ROOT/'build')
    parser.add_argument('--case', choices=['normal','faults'], default='normal')
    parser.add_argument('--seconds', type=int, default=30)
    parser.add_argument('--port', type=int, default=4000)
    args = parser.parse_args()
    if args.source == 'live' and args.case != 'normal':
        parser.error('Use the slide switch in Wokwi for live faults.')
    if not __debug__:
        parser.error('Run without python -O to keep validation enabled.')
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    station = args.bin.resolve()/'stgs_ground_station'
    bridge = args.bin.resolve()/'stgs_uno'
    offline = args.source != 'live'
    with contextlib.ExitStack() as stack:
        log = stack.enter_context((out/'station.log').open('wb'))
        proc = sp.Popen([station,'--udp','--bind','127.0.0.1','--port','9000',
                         '--output',out/'station.csv'], stdout=log, stderr=sp.STDOUT)
        stack.callback(stop, proc)
        ready(proc)
        streams = {role:Endpoint(stack, bridge, role, out) for role in ['rx','tx']}
        source = emulator if offline else live
        if offline and args.case == 'faults':
            streams['rx'].send(b'R,0,0,5800,2,0\r\n')  # Deliberately wrong CRC
        for line in source(args,out):
            if line[:2] not in (b'T,',b'R,'):
                continue
            endpoint = streams['rx' if line.startswith(b'R,') else 'tx']
            endpoint.send(line+b'\r\n')
            if offline:
                endpoint.row()
            else:
                while select.select([endpoint.proc.stdout],[],[],.035)[0]:
                    print(endpoint.row().decode().strip(),flush=True)
        time.sleep(.25)
        for endpoint in streams.values():
            if stop(endpoint.proc):
                raise RuntimeError(endpoint.role+' bridge failed')
            endpoint.csv.write(endpoint.proc.stdout.read())
        if stop(proc):
            raise RuntimeError('Station failed')
    if not rows(out/'rx.csv') or not rows(out/'tx.csv'):
        raise RuntimeError('Incomplete UART streams. Check the simulator and serial port.')
    with (out/'replay.log').open('wb') as log:
        sp.run([station,'--replay',out/'rx.stgf','--output',out/'replay.csv'],
               stdout=log,stderr=sp.STDOUT,check=True,timeout=15)
    if (out/'station.csv').read_bytes() != (out/'replay.csv').read_bytes():
        raise RuntimeError('UDP and replay exports differ')
    if offline:
        validate(out,args.case=='faults')
    report=sp.check_output([sys.executable,ROOT/'scripts/compare_uno.py',
                            out/'tx.csv',out/'rx.csv'],text=True)
    report+='UDP and STGF replay exports identical\n'
    print(report)
    (out/'report.txt').write_text(report)


if __name__ == '__main__':
    main()
