import pymupdf as f
from pdf2docx import Converter
a=f.open('output/pdf/CoopSync_AI_College_Template.pdf')
for i,y in zip([18,20,23,24,25,26,27,28,29],[214,362,334,192,192,212,221,213,439]):
 p=a[i-1];b=next(b[1] for b in p.get_text('blocks') if b[4].startswith('Figure '))
 r=f.Rect(101,y,536,b-3)
 pix=p.get_pixmap(clip=r,matrix=f.Matrix(3,3))
 p.add_redact_annot(r);p.apply_redactions(graphics=2);p.insert_image(r,pixmap=pix)
p=a[9]
for j in range(25,40):
 r=p.search_for(str(j))[-1]
 p.add_redact_annot(r)
p.apply_redactions()
for j in range(25,40):
 p.insert_text((483,205+32*(j-25)),str(j),fontname='tiro',fontsize=14)
a.save('tmp/pdfs/converted.pdf',deflate=True)
c=Converter('tmp/pdfs/converted.pdf')
c.convert('output/CoopSync_AI_Word.docx')
c.close()
