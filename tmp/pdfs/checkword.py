import pypdfium2 as pdf
from PIL import Image,ImageChops,ImageStat
import sys,re
a=pdf.PdfDocument('output/pdf/CoopSync_AI_College_Template.pdf')
b=pdf.PdfDocument('tmp/pdfs/'+sys.argv[1]+'.pdf')
print(len(b))
im=Image.new('RGB',(920,168*((len(b)+7)//8)),'#bbb')
def clean(p):
 return re.sub(r'[^a-z0-9]','',p.get_textpage().get_text_range().lower())
diffs=[]
for i,p in enumerate(b):
 x=p.render(scale=.19).to_pil().convert('RGB');im.paste(x,(i%8*115,i//8*168))
 if i<len(a):
  y=a[i].render(scale=.19).to_pil().convert('RGB')
  diffs.append((round(ImageStat.Stat(ImageChops.difference(x,y)).mean[0],2),i+1))
  if clean(p)!=clean(a[i]):print(i+1,len(clean(a[i])),len(clean(p)),end=' | ')
print(sorted(diffs,reverse=True)[:5])
im.save('tmp/pdfs/wordgrid.png')
