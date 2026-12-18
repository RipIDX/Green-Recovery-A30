"""Green Recovery portrait pages. Coordinates in 1080 x 1920 theme units."""
from xml.sax.saxutils import escape
BG, LINE, BAND, INK, MUTED, LINK = '#222222','#414141','#2D2D2D','#ECECEC','#BCBCBC','#60BBD2'
LIME='#69C848'
def box(x,y,w,h,c):
 return f'<fill color="{c}"><placement x="{x}" y="{y}" w="{w}" h="{h}"/></fill>'
def text(x,y,s,c=INK,font='s'):
 return f'<text color="{c}"><font resource="font_{font}"/><placement x="{x}" y="{y}"/><text>{escape(s)}</text></text>'
def button(x,y,w,h,title,to,kind='blue',params=None,pre=''):
 bg,edge,fg={'blue':('#286C80','#4995AA',INK),'tab':('#303030',LINE,MUTED),
 'active':('#29332A',LIME,'#A3E281'),'nav':('#252525','#252525',INK),
 'reset':(BG,'#B05C4A','#ED927D'),'green':('#123C2E','#27895A','#98E2AE')}[kind]
 actions=pre+''.join(f'<action function="set">{k}={escape(str(v))}</action>' for k,v in (params or {}).items())
 target=f'<action function="page">{to}</action>'
 if to.startswith('dropdown'):
  target=f'<action function="overlay">{to}</action>'
 elif to=='dismiss':
  target='<action function="overlay"/>'
 return box(x,y,w,h,edge)+f'<button><placement x="{x+3}" y="{y+3}" w="{w-6}" h="{h-6}"/><fill color="{bg}"/><highlight color="#FFFFFF35"/><font resource="font_s" color="{fg}"/><text>{title}</text><actions>{actions}{target}</actions></button>'
def top(name,active):
 s=f'<page name="{name}"><background color="{BG}"/>'+box(0,0,1080,126,'#252525')
 s+=text(34,32,'Green',INK,'m')+text(141,32,'Recovery',LINK,'m')
 for i,(label,to) in enumerate([('Status','main'),('System','dropdownSystem'),('Disks','dropdownDisks'),('Reboot','reboot')]):
  s+=button(330+184*i,8,180,109,label,to,'nav')
 s+=box(0,123,1080,3,LINE)
 for i,(label,to) in enumerate([('Overview','main'),('Install OS','osmenu'),('Layouts','linux00'),('Tools','tools')]):
  s+=button(36+i*254,162,245,105,label,to,'active' if label==active else 'tab')
 return s
def end(back='main'):
 return box(36,1788,1008,2,LINE)+text(40,1820,'Green Recovery 0.5  /  SM-A305FN',LINK)+text(850,1820,'%tw_time%',MUTED)+f'<action><touch key="back"/><action function="page">{back}</action></action></page>'
def row(y,values,cols=(62,436),head=False,h=98):
 s=box(36,y,1008,h,BAND if head else BG)+box(36,y+h-2,1008,2,LINE)
 for i,(x,label) in enumerate(zip(cols,values)):
  s+=text(x,y+(h-49)//2,label,INK if head or i else MUTED)
 return s
def overview():
 s=top('main2','Overview')+text(36,315,'System',INK,'l')
 for i,v in enumerate([('Model','Samsung Galaxy A30'),('Board profile','SM-A305FN  /  Exynos 7904'),('Architecture','ARM64'),('Battery','%tw_battery%'),('CPU temperature','%tw_cpu_temp% °C'),('Storage','%tw_storage_display_name%'),('Free space','%tw_storage_free_size% MB')]):
  s+=row(406+i*88,v,h=88)
 s+=text(36,1072,'Quick actions',INK,'m')
 for i,(label,to) in enumerate([('Install ZIP','install'),('Install IMG','install'),('Backup','backup'),('Restore','restore'),('Files','filemanagerlist'),('Mount','mount')]):
  s+=button(36+i%2*514,1150+i//2*141,494,116,label,to,'blue',{'tw_selectimage':i} if i<2 else {},'<action function="queueclear"/>' if i<2 else '')
 s+=box(36,1590,1008,151,BAND)+button(60,1610,550,110,'Create partition layout','linux00','active')+button(636,1610,382,110,'Settings','settings','green')
 return s+end()
def tools():
 s=top('tools','Tools')+text(36,320,'System tools',INK,'l')
 for i,(label,to) in enumerate([('File manager','filemanagerlist'),('Terminal','terminalcommand'),('Mount partitions','mount'),('Backup','backup'),('Restore','restore'),('Settings','settings'),('Advanced tools','advanced'),('Wipe options','wipe')]):
  y=433+i*158
  s+=row(y,(label,),h=158)+button(708,y+22,310,113,'Open',to,'reset' if to=='wipe' else 'blue')
 return s+end()
def install():
 s=top('osmenu','Install OS')+text(36,320,'Operating system',INK,'l')
 s+=row(448,('Target','Source','Action'),(60,410,757),True)
 for i,os in enumerate(['Linux','Windows','Android']):
  y=546+176*i
  s+=row(y,(os+' ARM64','ISO preview' if i<2 else 'Recovery ZIP'),(60,410),h=176)
  s+=button(695,y+29,324,118,'Select file','oschoose' if i<2 else 'install','blue',dict(green_os=os,green_iso='',green_dir='/sdcard') if i<2 else dict(tw_selectimage=0),'' if i<2 else '<action function="queueclear"/>')
 s+=text(44,1160,'Linux and Windows require a device port.',LINK)+text(44,1232,'ISO preview only checks file presence.',MUTED)+text(44,1304,'Android ZIP packages can modify partitions.',MUTED)
 return s+button(36,1510,490,124,'Partition layouts','linux00','active')+end()
def layout(os,i,j):
 sizes=[16,24,32] if os=='linux' else [32,40,48]
 size,efi=sizes[i],[256,512,1024][j]
 name=f'{os}{i}{j}'
 s=top(name,'Layouts')+text(36,305,'Partition layout',INK,'l')
 for k,t in enumerate(['linux','windows']):
  s+=button(36+514*k,400,494,106,t.title()+' ARM64',f'{t}{i}{j}','active' if t==os else 'tab')
 for k,(label,v) in enumerate([('Disk budget',str(size)+' GiB'),('EFI size',str(efi)+' MiB')]):
  y=555+k*132
  s+=row(y,(label,v),(56,448),h=132)
  for m,d in enumerate([-1,1]):
   idx=[i,j];idx[k]=(idx[k]+d)%3
   s+=button(758+140*m,y+10,124,110,['-','+'][m],f'{os}{idx[0]}{idx[1]}')
 cols=(56,420,716)
 s+=row(885,('Partition','Format','Size'),cols,True)
 data=[('EFI','FAT32',f'{efi} MiB')]
 if os=='windows':data.append(('MSR','Reserved','16 MiB'))
 data.append(('Root' if os=='linux' else 'Windows','EXT4' if os=='linux' else 'NTFS',str(size*1024-efi-2-(16 if os=='windows' else 0))+' MiB'))
 for k,v in enumerate(data):s+=row(983+98*k,v,cols)
 s+=text(40,1315,'GPT template only. Phone storage is unchanged.',MUTED)+text(40,1390,f'Export: /tmp/green-{os}.gpt',LINK)+text(40,1460,'Copy before reboot. No filesystems created.',MUTED)
 s+=box(36,1580,1008,166,BAND)+button(390,1608,394,110,'Create GPT','action_page','green',dict(tw_action='cmd',tw_action_param=f'/sbin/sh /twres/layout.sh {os} {size} {efi}',tw_back=name,tw_has_action2=0,tw_action_text1='Create GPT template',tw_action_text2='Temporary file only',tw_complete_text1='GPT export finished'))+button(806,1608,210,110,'Reset',os+'00','reset')
 return s+end()
def dropdown(title,x,items):
 s=f'<page name="dropdown{title}">'+box(x-5,115,446,len(items)*110+118,LINE)
 for i,(label,to) in enumerate(items):
  s+=button(x,120+i*110,436,110,label,to,'active' if not i else 'tab',pre='<action function="overlay"/>')
 s+=button(x,120+len(items)*110,436,106,'Close','dismiss','tab')
 return s+'<action><touch key="back"/><action function="overlay"/></action></page>'
def panel():
 filters=dropdown('System',476,[('Install OS','osmenu'),('Backup','backup'),('Restore','restore'),('Settings','settings'),('Terminal','terminalcommand')])
 filters+=dropdown('Disks',608,[('Partition layout','linux00'),('Mount','mount'),('File manager','filemanagerlist'),('Wipe options','wipe')])
 return filters+overview()+tools()+install()+''.join(layout(o,i,j) for o in ['linux','windows'] for i in range(3) for j in range(3))
