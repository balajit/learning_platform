"""Split a PDF into one file per page: pdfs/ap_physics/p0001.pdf ... ."""
import fitz
import sys
import time

SRC = '/Users/rajani/Documents/APCollegePhysics-OP.pdf'
OUT = '/Users/rajani/workspace/apps/learning_platform/pdfs/ap_physics'

t0 = time.time()
src = fitz.open(SRC)
n = src.page_count
for i in range(n):
    d = fitz.open()
    d.insert_pdf(src, from_page=i, to_page=i)
    d.save(f'{OUT}/p{i + 1:04d}.pdf')
    d.close()
print(f'split {n} pages in {time.time() - t0:.1f}s')
