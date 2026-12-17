using System;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;

internal static class AdminCertificate {
 static void Length(Stream stream,int size) {
  if(size<128)stream.WriteByte((byte)size);
  else if(size<256){stream.WriteByte(129);stream.WriteByte((byte)size);}
  else{stream.WriteByte(130);stream.WriteByte((byte)(size>>8));stream.WriteByte((byte)size);}
 }
 static void Integer(Stream stream,byte[] data) {
  int offset=0;
  while(offset<data.Length-1&&data[offset]==0)offset++;
  bool prefix=data[offset]>=128;
  stream.WriteByte(2);Length(stream,data.Length-offset+(prefix?1:0));
  if(prefix)stream.WriteByte(0);
  stream.Write(data,offset,data.Length-offset);
 }
 static byte[] PrivateKey(RSAParameters key){
  using(var fields=new MemoryStream())using(var seq=new MemoryStream()){
   Integer(fields,new byte[]{0});
   foreach(var part in new[]{key.Modulus,key.Exponent,key.D,key.P,key.Q,key.DP,key.DQ,key.InverseQ})Integer(fields,part);
   seq.WriteByte(48);Length(seq,(int)fields.Length);fields.WriteTo(seq);
   return seq.ToArray();
  }
 }
 static int Main(string[] args){
  try{
   if(args.Length!=1||!Console.IsOutputRedirected)return 2;
   var ip=IPAddress.Parse(args[0]);var b=ip.GetAddressBytes();
   if(ip.ToString()!=args[0]||b.Length!=4||!(b[0]==10||b[0]==172&&b[1]>=16&&b[1]<=31||b[0]==192&&b[1]==168))return 2;
   using(var rsa=new RSACryptoServiceProvider(2048,new CspParameters(24){Flags=CspProviderFlags.CreateEphemeralKey})){
    var request=new CertificateRequest("CN=Radio Valley Live Admin",rsa,HashAlgorithmName.SHA256,RSASignaturePadding.Pkcs1);
    var san=new SubjectAlternativeNameBuilder();san.AddIpAddress(ip);
    request.CertificateExtensions.Add(san.Build());
    request.CertificateExtensions.Add(new X509BasicConstraintsExtension(false,false,0,true));
    request.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.DigitalSignature|X509KeyUsageFlags.KeyEncipherment,true));
    request.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(new OidCollection{new Oid("1.3.6.1.5.5.7.3.1")},false));
    request.CertificateExtensions.Add(new X509SubjectKeyIdentifierExtension(request.PublicKey,false));
    var now=DateTimeOffset.UtcNow;
    using(var cert=request.CreateSelfSigned(now.AddMinutes(-5),now.AddDays(365))){
     var key=PrivateKey(rsa.ExportParameters(true));
     try {
      Console.WriteLine(Convert.ToBase64String(cert.RawData));
      Console.WriteLine(Convert.ToBase64String(key));
     } finally {Array.Clear(key,0,key.Length);}
    }
   }
   return 0;
  }catch{return 3;}
 }
}
