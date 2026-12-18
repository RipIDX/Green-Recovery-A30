"""Run on Linux with gdisk installed. Only temporary regular files are used."""
import itertools,struct,subprocess,tempfile,zlib
from pathlib import Path
with tempfile.TemporaryDirectory() as folder:
 script=Path(folder)/'test.sh'
 script.write_text(Path('layout.sh').read_text().replace('/tmp/',folder+'/'))
 def run(*args):
  return subprocess.run(['sh',str(script),*map(str,args)],capture_output=True)
 for system,sizes in [('linux',[16,24,32]),('windows',[32,40,48])]:
  for size,efi in itertools.product(sizes,(256,512,1024)):
   result=run(system,size,efi)
   assert result.returncode==0,result.stderr
   table=(Path(folder)/f'green-{system}.gpt').read_bytes()
   assert table[512:520]==b'EFI PART' and table[1024:1032]==b'EFI PART'
   entries=table[1536:]
   assert zlib.crc32(entries)==struct.unpack_from('<I',table,512+88)[0]
   offset=2048
   targets=[('EFI',efi)]
   if system=='windows':targets.append(('MSR',16))
   targets.append(('Windows' if system=='windows' else 'rootfs',size*1024-2-sum(m for _,m in targets)))
   for k,(label,mib) in enumerate(targets):
    record=entries[k*128:k*128+128]
    assert record[56:].decode('utf-16-le').rstrip(chr(0))==label
    first,last=struct.unpack_from('<QQ',record,32)
    assert first==offset and last+1-first==mib*2048
    offset=last+1
   assert offset==size*2097152-2048
 assert run('linux',0,256).returncode!=0
 assert run('invalid',32,256).returncode!=0
 print('18 GPT layouts verified')
