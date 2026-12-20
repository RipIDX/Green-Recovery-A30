from make_linux import SOURCE,OUT,parse,read_archive,gzip
from desktop.artwork import artwork
ref=SOURCE.read_bytes()
a,r,*_=parse(ref)
tw=read_archive(gzip.decompress(ref[a:a+r]))
artwork(tw['twres/fonts/RobotoCondensed-Regular.ttf'][1],OUT)
