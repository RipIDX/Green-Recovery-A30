import pycdlib,io,json,pathlib
for system,needs in [('Linux',['kernel','initramfs','device-tree','rootfs','firmware']),('Windows',['UEFI','ACPI','ARM64 drivers','Windows ARM64 installation media'])]:
 p=system+'-A30-TEMPLATE'
 config=dict(system=system,arch='arm64',device='SM-A305FN',soc='Exynos 7904',mode='native-single',target='internal',status='template',required=needs,payloads=[],layout=None,allow_erase=False,allow_install=False)
 raw=json.dumps(config,indent=2).encode()
 pathlib.Path(p+'.json').write_bytes(raw)
 cd=pycdlib.PyCdlib()
 cd.new(vol_ident='A30_'+system.upper()+'_TEST')
 for name,data in [('PORT.JSN',raw),('README.TXT',b'Non-bootable template only. No OS or boot files. Do not flash. PORT.JSN contains JSON.')]:
  cd.add_fp(io.BytesIO(data),len(data),iso_path='/'+name+';1')
 cd.write(p+'.iso');cd.close()
 cd.open(p+'.iso')
 f=io.BytesIO()
 cd.get_file_from_iso_fp(f,iso_path='/PORT.JSN;1')
 assert json.loads(f.getvalue())==config
 cd.close()
