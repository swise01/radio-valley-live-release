using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Security.Cryptography;
using System.Text.RegularExpressions;

internal static class StableDownload {
 const string Repo="swise01/radio-valley-live-release";
 const string Latest="https://api.github.com/repos/"+Repo+"/releases/latest";
 const string Releases="https://github.com/"+Repo+"/releases/";
 const int MaxJson=2*1024*1024;
 [DataContract] internal sealed class Release {
  [DataMember(IsRequired=true)] public string tag_name;
  [DataMember(IsRequired=true)] public string html_url;
  [DataMember(IsRequired=true)] public bool draft;
  [DataMember(IsRequired=true)] public bool prerelease;
  [DataMember(IsRequired=true)] public Asset[] assets;
 }
 [DataContract] internal sealed class Asset {
  [DataMember] public string name;
  [DataMember] public string state;
  [DataMember] public string browser_download_url;
  [DataMember] public string digest;
  [DataMember] public long size;
 }
 [DataContract] sealed class Package {
  [DataMember] public int schema;
  [DataMember] public int bootstrapProtocol;
  [DataMember] public string version;
  [DataMember] public string platform;
 }
 static void Require(bool valid,string error){if(!valid)throw new InvalidDataException(error);}
 internal static void CheckArchitecture(bool is64,ushort cpu){
  Require(is64 && cpu==9,"Use Windows x64 on an Intel or AMD PC.");
 }
 static T ReadJson<T>(byte[] data) where T:class {
  try {
   using(var s=new MemoryStream(data)){
    var result=new DataContractJsonSerializer(typeof(T)).ReadObject(s) as T;
    Require(result!=null,"Empty release or package metadata.");
    return result;
   }
  } catch(SerializationException){throw new InvalidDataException("Invalid release or package metadata. Retry later.");}
 }
 internal static Asset Select(byte[] data,out string version){
  Require(data.Length>0 && data.Length<=MaxJson,"GitHub release metadata is missing or too large.");
  var r=ReadJson<Release>(data);
  Require(!r.draft&&!r.prerelease&&Regex.IsMatch(r.tag_name??"",@"\Av(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}\z")&&
    r.html_url==Releases+"tag/"+r.tag_name,"No compatible stable release was found in the official repository.");
  version=r.tag_name.Substring(1);
  Require(new Version(version)>=new Version(1,1,0),"The official release predates this installer.");
  string name="Radio-Valley-Live-"+version+"-Windows-x64.zip";
  Require(r.assets!=null && r.assets.Length<=100,"Invalid release file list.");
  Asset found=null;
  foreach(var a in r.assets){
   if(a==null || !String.Equals(a.name,name,StringComparison.OrdinalIgnoreCase))continue;
   Require(found==null && a.name==name,"Ambiguous Windows release archive.");
   found=a;
  }
  Require(found!=null && found.state=="uploaded" && found.browser_download_url==Releases+"download/"+r.tag_name+"/"+name,
   "The official release has no matching Windows x64 ZIP. Try again after publication is complete.");
  Require(found.size>0 && found.size<=512000000 && Regex.IsMatch(found.digest??"",@"\Asha256:[0-9a-f]{64}\z"),
   "GitHub did not provide a usable Windows archive size and SHA-256. Download stopped.");
  return found;
 }
 internal static Uri Delivery(string location){
  Uri u;
  Require(Uri.TryCreate(location,UriKind.Absolute,out u) && u.Scheme=="https" && u.IsDefaultPort &&
   u.UserInfo=="" && u.Fragment=="" && u.Host=="release-assets.githubusercontent.com" &&
   Regex.IsMatch(u.AbsolutePath,@"\A/github-production-release-asset/[0-9]+/[A-Za-z0-9-]+\z"),
   "GitHub returned an unexpected download destination. Setup stopped.");
  return u;
 }
 internal static void Copy(Stream source,Stream sink,Asset a,Stopwatch time){
  long count=0,limit=a==null?MaxJson:a.size;
  var buffer=new byte[65536];
  using(var sha=SHA256.Create()){
   int n;
   while((n=source.Read(buffer,0,buffer.Length))>0){
    if(time.Elapsed.TotalSeconds>300)throw new IOException("Download timed out. Check Internet access and retry.");
    count+=n;
    Require(count<=limit,"GitHub sent more data than expected.");
    sha.TransformBlock(buffer,0,n,buffer,0);
    sink.Write(buffer,0,n);
   }
   sha.TransformFinalBlock(buffer,0,0);
   if(a!=null){
    Require(count==a.size,"Download was incomplete. Check Internet access and retry.");
    Require("sha256:"+BitConverter.ToString(sha.Hash).Replace("-","").ToLowerInvariant()==a.digest,
     "The downloaded ZIP failed SHA-256 verification. Setup stopped. Do not use this file.");
   }
  }
 }
 internal static string Failure(int status){
  if(status==429||status==403)return "GitHub refused access or its request limit was reached. Wait and retry.";
  if(status==404)return "The official release or Windows ZIP is unavailable. Retry after publication.";
  return "GitHub could not be reached securely. Check Internet access and retry later.";
 }
 static void Fetch(Asset a,Stream sink){
  var url=new Uri(a==null?Latest:a.browser_download_url);
  var time=Stopwatch.StartNew();
  try{
   for(int step=0;step<2;step++){
    var q=(HttpWebRequest)WebRequest.Create(url);
    q.Method="GET";q.UserAgent="Radio-Valley-Live-Setup/1.1";q.AllowAutoRedirect=false;
    q.UseDefaultCredentials=false;q.MaximumResponseHeadersLength=64;
    q.Timeout=25000;q.ReadWriteTimeout=30000;
    q.CachePolicy=new System.Net.Cache.RequestCachePolicy(System.Net.Cache.RequestCacheLevel.NoCacheNoStore);
    q.Accept=a==null?"application/vnd.github+json":"application/octet-stream";
    using(var response=(HttpWebResponse)q.GetResponse()){
     if(a!=null && step==0 && response.StatusCode==HttpStatusCode.Found){
      url=Delivery(response.Headers["Location"]);continue;
     }
     Require(response.StatusCode==HttpStatusCode.OK,"Unexpected GitHub response. Setup stopped.");
     if(response.ContentLength>=0)
      Require(a==null?response.ContentLength<=MaxJson:response.ContentLength==a.size,"Unexpected release file size.");
     using(var stream=response.GetResponseStream())Copy(stream,sink,a,time);
     return;
    }
   }
   throw new IOException("Unexpected GitHub redirect.");
  }catch(WebException ex){
   using(var r=ex.Response as HttpWebResponse)throw new IOException(Failure(r==null?0:(int)r.StatusCode));
  }
 }
 internal static string Download(Stream archive,Action<string,string> stage,string installed){
  stage("Checking GitHub","Looking for the latest stable Radio Valley Live release. Internet access is required.");
  string version;
  Asset a;
  using(var s=new MemoryStream()){Fetch(null,s);a=Select(s.ToArray(),out version);}
  if(installed!=null)WindowsInstalledProduct.RequireNewer(installed,version);
  stage("Downloading Radio Valley Live "+version,"Verifying the Windows x64 download against GitHub’s SHA-256 before installation.");
  Fetch(a,archive);
  return version;
 }
 internal static void Extract(Stream file,string folder,string version){
  file.Position=0;
  using(var zip=new ZipArchive(file,ZipArchiveMode.Read,true)){
   var paths=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
   long left=1536000000;
   Require(zip.Entries.Count>0 && zip.Entries.Count<=7501,"Invalid file count in Windows ZIP.");
   foreach(var entry in zip.Entries){
    string name=entry.FullName;
    Require(name.StartsWith("Radio Valley Live/",StringComparison.Ordinal) && paths.Add(name)
     && !Regex.IsMatch(name,@"[\\:*?""<>|\x00-\x1f]") && (left-=entry.Length)>=0
     && ((entry.ExternalAttributes>>16)&0xf000)!=0xa000,"Unexpected Windows ZIP member.");
    foreach(string part in name.Split('/'))Require(part.Length>0&&!part.EndsWith(".")&&!part.EndsWith(" "),"Invalid Windows ZIP path.");
   }
   var info=zip.GetEntry("Radio Valley Live/rvl-windows-package.json");
   Require(info!=null && info.Length<=4096,"The Windows package descriptor is missing or too large.");
   using(var input=info.Open())using(var ms=new MemoryStream()){
    input.CopyTo(ms);
    var p=ReadJson<Package>(ms.ToArray());
    Require(p.schema==1&&p.bootstrapProtocol==1&&p.version==version&&p.platform=="windows-x64",
      "The release version, architecture or installer protocol does not match. Check for a newer installer.");
   }
   zip.ExtractToDirectory(folder);
  }
 }
}
