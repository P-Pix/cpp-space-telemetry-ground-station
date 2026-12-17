"""Loopback-only RFC2217 transport test using a captured AVR UART transcript."""
import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path
import serial
from serial.rfc2217 import PortManager

class Peer:
    def __init__(self, sock):
        self.sock = sock

    def write(self, data):
        self.sock.sendall(data)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('transcript', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--bin',type=Path, default=Path(__file__).resolve().parents[1]/'build')
    args=parser.parse_args()
    with socket.socket() as listener, serial.serial_for_url('loop://',115200) as uart:
        listener.bind(('127.0.0.1',0))
        listener.listen(1)
        listener.settimeout(8)
        client=subprocess.Popen([sys.executable,Path(__file__).with_name('run.py'),'live',
            args.output,'--bin',args.bin,'--port',str(listener.getsockname()[1]),'--seconds','4'])
        try:
            sock,_=listener.accept()
            with sock:
                manager=PortManager(uart,Peer(sock))
                sock.settimeout(.03)
                start=time.monotonic()
                lines=args.transcript.read_bytes().splitlines()
                idx=0
                while time.monotonic()-start<12:
                    try:
                        data=sock.recv(2048)
                        if not data:
                            break
                        list(manager.filter(data))
                    except socket.timeout:
                        pass
                    if time.monotonic()-start>1 and idx<len(lines):
                        sock.sendall(b''.join(manager.escape(lines[idx]+b'\r\n')))
                        idx+=1
            if client.wait(timeout=6):
                raise RuntimeError('RFC2217 client failed')
            if args.output.joinpath('uart.txt').read_bytes().splitlines()!=lines:
                raise RuntimeError('UART stream mismatch')
        finally:
            if client.poll() is None:
                client.kill()
                client.wait()

if __name__=='__main__':
    main()
