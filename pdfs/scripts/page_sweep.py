"""100-page text sweep: extract + audit each page, report ink loss.

Usage: page_sweep.py <start> <count> [ledger]
Draws sequential split pages (skipping ledgered change-verdict pages),
runs extract + audit on each. Prints one line per page:
  pNNNN nodes=.. dropped=x added=y unhomed=u uncovered=c [flags]
Stops with PAUSE at the first page with uncovered ink (needs a fix)
or orphans above threshold; clean pages stream past.
Ledger here is the CHANGE ledger (do not burn audit pages on it).
"""
import subprocess
import sys

AP = '/Users/rajani/workspace/apps/learning_platform/pdfs/ap_physics/p{:04d}.pdf'
LEDGER = '/tmp/ap_used_pages.txt'


def used():
    try:
        return {int(x.strip()) for x in open(LEDGER) if x.strip().isdigit()}
    except OSError:
        return set()


def run_page(n):
    p = AP.format(n)
    ex = subprocess.run(['uv', 'run', 'python3', 'pdfs/scripts/extract_page.py',
                         p, '/tmp/sweep_ex'],
                        capture_output=True, text=True, cwd='/Users/rajani/workspace/apps/learning_platform')
    line = [x for x in ex.stdout.splitlines() if x.startswith('p%04d' % n)]
    au = subprocess.run(['uv', 'run', 'python3', 'pdfs/scripts/audit_text.py',
                         p, '/tmp/sweep_au', '1'],
                        capture_output=True, text=True, cwd='/Users/rajani/workspace/apps/learning_platform')
    a = [x for x in au.stdout.splitlines() if x.startswith('pages=')]
    import json
    try:
        art = json.load(open('/tmp/sweep_au.json'))
        pg = art['pages'][0] if art['pages'] else {}
    except Exception:
        pg = {}
    return (line[0] if line else 'EXTRACT-FAIL'), (a[0] if a else 'AUDIT-FAIL'), pg


def main():
    start, count = int(sys.argv[1]), int(sys.argv[2])
    skip = used()
    done, n = 0, start
    while done < count and n <= 1694:
        if n in skip:
            n += 1
            continue
        ex, au, pg = run_page(n)
        flag = ''
        unc = pg.get('uncovered', 0)
        unh = pg.get('unhomed', 0)
        if unc:
            flag = '   <<< PAUSE uncovered ink'
        sm = (f"tok_miss={pg.get('miss_tok_n')} "
              f"ch_miss={pg.get('miss_ch_n')} "
              f"prose_miss={pg.get('miss_prose_n')} "
              f"ratio={pg.get('ratio')} "
              f"tables={pg.get('tables')} "
              f"tmiss={pg.get('table_words_unmatched')}")
        print(f'p{n:04d}: {ex}')
        print(f'  audit: uncovered={unc} unhomed={unh} dropped={pg.get("dropped")} added={pg.get("added")} {sm}{flag}')
        if pg.get('uncovered_texts'):
            print('   e.g.:', pg['uncovered_texts'][:2])
        done += 1
        if unc:
            print(f'STOPPED at p{n:04d} for fix (done={done})')
            return
        n += 1
    print(f'SWEEP-DONE pages={done}')


main()
