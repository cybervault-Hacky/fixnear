import ctypes as c,os
from pathlib import Path
lib=c.CDLL('/tmp/fixnear-phase13/browser-libs/lib/libnss3.so')
db=Path.home()/'.pki/nssdb';db.mkdir(parents=True,exist_ok=True)
lib.NSS_InitReadWrite.argtypes=[c.c_char_p];lib.NSS_InitReadWrite.restype=c.c_int
assert lib.NSS_InitReadWrite(('sql:'+str(db)).encode())==0
import ssl
class SECItem(c.Structure): _fields_=[('type',c.c_uint),('data',c.POINTER(c.c_ubyte)),('len',c.c_uint)]
der=ssl.PEM_cert_to_DER_cert(Path('/tmp/fixnear-phase13-closure/tls/ca.pem').read_text());buf=(c.c_ubyte*len(der)).from_buffer_copy(der);item=SECItem(0,buf,len(der))
lib.CERT_GetDefaultCertDB.restype=c.c_void_p
lib.CERT_NewTempCertificate.argtypes=[c.c_void_p,c.POINTER(SECItem),c.c_char_p,c.c_int,c.c_int];lib.CERT_NewTempCertificate.restype=c.c_void_p
cert=lib.CERT_NewTempCertificate(lib.CERT_GetDefaultCertDB(),c.byref(item),b'FixNear disposable acceptance CA',0,1);assert cert
class Trust(c.Structure): _fields_=[('ssl',c.c_uint),('email',c.c_uint),('object',c.c_uint)]
lib.PK11_GetInternalKeySlot.restype=c.c_void_p
slot=lib.PK11_GetInternalKeySlot();assert slot
lib.PK11_NeedUserInit.argtypes=[c.c_void_p]
lib.PK11_InitPin.argtypes=[c.c_void_p,c.c_char_p,c.c_char_p]
if lib.PK11_NeedUserInit(slot): assert lib.PK11_InitPin(slot,None,b'')==0
lib.PK11_ImportCert.argtypes=[c.c_void_p,c.c_void_p,c.c_ulong,c.c_char_p,c.c_int]
assert lib.PK11_ImportCert(slot,cert,0,b'FixNear disposable acceptance CA',0)==0
lib.CERT_ChangeCertTrust.argtypes=[c.c_void_p,c.c_void_p,c.POINTER(Trust)]
assert lib.CERT_ChangeCertTrust(lib.CERT_GetDefaultCertDB(),cert,c.byref(Trust(0x18,0,0)))==0
print('Disposable CA trusted in NSS; no TLS validation bypass.')
