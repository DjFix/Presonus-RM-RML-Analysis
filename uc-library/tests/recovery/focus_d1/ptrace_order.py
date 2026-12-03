"""Linux x86_64 two real hardware counter watchpoints on owned child only."""
import argparse,ctypes,errno,json,os,signal,sys
p=argparse.ArgumentParser();p.add_argument('--executable',required=True);p.add_argument('--out',required=True);a=p.parse_args()
libc=ctypes.CDLL(None,use_errno=True);libc.ptrace.restype=ctypes.c_long
# Linux x86_64 struct user u_debugreg offset, checked separately with compiler.
DR=848
def trace(request,pid,address=0,data=0):
 ctypes.set_errno(0);v=libc.ptrace(request,pid,ctypes.c_void_p(address),ctypes.c_void_p(data))
 if v == -1 and ctypes.get_errno():raise OSError(ctypes.get_errno(),os.strerror(ctypes.get_errno()))
 return v
r,w=os.pipe();pid=os.fork()
if pid==0:
 try:
  os.close(r);os.dup2(w,1);os.close(w);trace(0,0);os.environ['FOCUS_D1_PTRACE']='1';os.execv(a.executable,[a.executable])
 except BaseException:os._exit(127)
os.close(w);stream=os.fdopen(r);records=[];active=None
try:
 _,status=os.waitpid(pid,0)
 assert os.WIFSTOPPED(status) and os.WSTOPSIG(status)==signal.SIGTRAP
 trace(7,pid)
 while True:
  _,status=os.waitpid(pid,0)
  if os.WIFEXITED(status):assert os.WEXITSTATUS(status)==0;break
  assert os.WIFSTOPPED(status),status
  sig=os.WSTOPSIG(status)
  if sig==signal.SIGSTOP:
   line=stream.readline().strip()
   # Ordinary case receipts may precede next BEGIN.
   while line and not (line.startswith('BEGIN ') or line=='END'):line=stream.readline().strip()
   if line.startswith('BEGIN '):
    _,case,aa,bb=line.split();active={'case':int(case),'writes':[],'addresses':[int(aa,16),int(bb,16)]};records.append(active)
    for i,addr in enumerate(active['addresses']):trace(6,pid,DR+8*i,addr)
    trace(6,pid,DR+6*8,0);trace(6,pid,DR+7*8,5|(13<<16)|(13<<20))
   else:
    assert line=='END' and active is not None
    trace(6,pid,DR+7*8,0);active=None
  elif sig==signal.SIGTRAP:
   assert active is not None
   hits=trace(3,pid,DR+6*8)
   assert hits&3
   for i,label in enumerate(['A','B']):
    if hits&(1<<i):active['writes'].append([label,trace(2,pid,active['addresses'][i])&0xffffffff])
   trace(6,pid,DR+6*8,0)
  else:raise RuntimeError('Unexpected child signal '+str(sig))
  trace(7,pid)
 assert len(records)==30 and active is None
 for row in records:
  resource=(row['case']//3)%5
  assert row['writes']==[[],[['A',0]],[['B',0]],[['B',0],['A',0]],[['A',1],['A',0]]][resource],row
 with open(a.out,'x') as out:json.dump({'passed':True,'mechanism':'PTRACE_TRACEME child; x86_64 DR0/DR1 actual counter write watchpoints','cases':records},out,indent=2)
 print('30 exact-D1 live-counter temporal-order cases passed')
except BaseException:
 try:os.kill(pid,signal.SIGKILL);os.waitpid(pid,0)
 except ProcessLookupError:pass
 raise
