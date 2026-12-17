import ctypes as C, struct, time
from PIL import Image
d=C.CDLL("libcuda.so.1")
def call(n,*a):
  r=getattr(d,n)(*a)
  if r: raise RuntimeError((n,r))
def f(v): return '0f'+struct.pack('>f',v).hex()
src=[]
def a(s): src.append(s+';')
a('mov.u32 %r1,%ctaid.x');a('mov.u32 %r2,%ntid.x');a('mov.u32 %r3,%tid.x');a('mad.lo.u32 %r4,%r1,%r2,%r3');a('setp.ge.u32 %p,%r4,8294400');a('@%p bra DONE');a('rem.u32 %r5,%r4,3840');a('div.u32 %r6,%r4,3840');a('cvt.rn.f32.u32 %f1,%r5');a('cvt.rn.f32.u32 %f2,%r6')
def op(k,t,l,r):
  a(f'{k}.f32 %f{t},'+(f'%f{l}' if isinstance(l,int) else f(l))+','+(f'%f{r}' if isinstance(r,int) else f(r)))
def mul(t,l,r): op('mul',t,l,r)
def add(t,l,r): op('add',t,l,r)
mul(1,1,1.0/3840);mul(2,2,1.0/2160);add(3,1,-0.72);add(4,2,-0.36);mul(5,3,3);mul(6,4,4);a('sin.approx.f32 %f5,%f5');a('cos.approx.f32 %f6,%f6');mul(7,3,3);mul(8,4,4);mul(7,7,1.9);mul(8,8,.73);add(7,7,8);mul(5,5,.075);mul(6,6,.06);add(7,7,5);add(7,7,6);add(7,7,.12);a('sqrt.approx.f32 %f7,%f7');mul(7,7,31.);a('cvt.rmi.f32.f32 %f8,%f7');op('sub',7,7,8);add(7,7,-.5);a('abs.f32 %f7,%f7');add(7,7,-.45);mul(7,7,-12.);a('max.f32 %f7,%f7,0f00000000');a('min.f32 %f7,%f7,0f3f800000');a('mov.f32 %f8,0f3f800000');op('sub',7,8,7);mul(9,1,1);mul(7,7,9)
for i,(base,amount) in enumerate([(20,53),(47,74),(41,59)],10):
  mul(i,7,float(amount));add(i,i,float(base));a(f'cvt.rni.u32.f32 %r{i},%f{i}')
a('shl.b32 %r11,%r11,8');a('shl.b32 %r12,%r12,16');a('or.b32 %r10,%r10,%r11');a('or.b32 %r10,%r10,%r12');a('or.b32 %r10,%r10,0xff000000');a('ld.param.u64 %rd1,[output]');a('mul.wide.u32 %rd2,%r4,4');a('add.u64 %rd3,%rd1,%rd2');a('st.global.u32 [%rd3],%r10')
code='.version 6.0\n.target sm_52\n.address_size 64\n.visible .entry paint(.param .u64 output){\n.reg .pred %p;\n.reg .b32 %r<20>;\n.reg .b64 %rd<5>;\n.reg .f32 %f<20>;\n'+'\n'.join(src)+'\nDONE: ret;\n}'
dev=C.c_int();ctx=C.c_void_p();m=C.c_void_p();fn=C.c_void_p();ptr=C.c_uint64();name=C.create_string_buffer(160)
call('cuInit',0);call('cuDeviceGet',C.byref(dev),0);call('cuDeviceGetName',name,160,dev);call('cuCtxCreate_v2',C.byref(ctx),0,dev)
call('cuModuleLoadData',C.byref(m),C.c_char_p(code.encode()));call('cuModuleGetFunction',C.byref(fn),m,C.c_char_p(b'paint'))
size=C.c_size_t(3840*2160*4);call('cuMemAlloc_v2',C.byref(ptr),size);args=(C.c_void_p*1)(C.addressof(ptr))
t=time.perf_counter();call('cuLaunchKernel',fn,32400,1,1,256,1,1,0,None,args,None);call('cuCtxSynchronize');print(name.value.decode(),f'{(time.perf_counter()-t)*1000:.2f} ms CUDA kernel; output 3840×2160')
raw=C.create_string_buffer(size.value);call('cuMemcpyDtoH_v2',raw,ptr,size);call('cuMemFree_v2',ptr);call('cuCtxDestroy_v2',ctx)
img=Image.frombytes('RGBA',(3840,2160),raw.raw).convert('RGB');img.save('career-contours.webp',quality=79,method=5)
img.thumbnail((1280,720),Image.Resampling.LANCZOS);img.save('career-contours-small.webp',quality=80,method=5)

