"""Compare one uninterrupted TX run with an RX capture covering the whole run."""
import csv
import sys


def load(path, role):
    samples = {}
    previous = -1
    with open(path, newline='', encoding='ascii') as f:
        for row in csv.DictReader(f):
            seq = int(row['seq'])
            if row['role'] != role or seq <= previous:
                sys.exit(f'{path}: wrong role, duplicate, wrap or reboot. Start a fresh run.')
            previous = seq
            samples[seq, int(row['uptime_ms'])] = row
    return samples


if len(sys.argv) != 3:
    sys.exit('Usage: python3 scripts/compare_uno.py tx.csv rx.csv')
tx = load(sys.argv[1], 'T')
rx = load(sys.argv[2], 'R')
if not tx:
    sys.exit('No TX data')
common = tx.keys() & rx.keys()
missing = tx.keys() - rx.keys()
print(f'TX logged: {len(tx)} | matched: {len(common)} | absent at RX: {len(missing)} '
      f'({100*len(missing)/len(tx):.2f}%) | RX only: {len(rx)-len(common)}')
print('TX without ACK:', sum(r['ack'] == '0' for r in tx.values()))
print('Received despite missing ACK:', sum(tx[k]['ack'] == '0' for k in common))
print('Echo mismatches:', sum(tx[k]['echo_us'] != rx[k]['echo_us'] for k in common))
print('First missing sequences:', [s for s, _ in sorted(missing)[:10]])
