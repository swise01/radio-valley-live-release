using System;
using System.IO;
using System.Diagnostics;
using System.IO.Compression;
using System.Text;
using System.Security.Cryptography;
using System.Text.Json;
using System.Linq;
using D=StableDownload;
class WindowsInstalledProduct {
 public static void RequireNewer(string before,string after){throw new Exception("network not available in fixture");}
}
class Checks {
 static int n;
 static void ok(bool b){if(!b)throw new Exception("assertion "+n);n++;}
 static void deny(Action a){try{a();}catch(InvalidDataException){n++;return;}throw new Exception("expected refusal "+n);}
 static string sha(byte[] b){return "sha256:"+Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();}
 static string Meta(string v,byte[] b){
  string root="https://github.com/swise01/radio-valley-live-release/releases/";
  var name="Radio-Valley-Live-"+v+"-Windows-x64.zip";
  var asset=new {name,state="uploaded",browser_download_url=root+"download/v"+v+"/"+name,digest=sha(b),size=b.Length};
  return JsonSerializer.Serialize(new {tag_name="v"+v,html_url=root+"tag/v"+v,draft=false,prerelease=false,assets=new object[]{new {name="Linux.run"},asset}});
 }
 static byte[] Zip(string v){
  using var s=new MemoryStream();
  using(var z=new ZipArchive(s,ZipArchiveMode.Create,true)){
   var e=z.CreateEntry("Radio Valley Live/rvl-windows-package.json");
   using(var w=new StreamWriter(e.Open()))w.Write(JsonSerializer.Serialize(new {version=v,schema=1,bootstrapProtocol=1,platform="windows-x64"}));
   using(var f=z.CreateEntry("Radio Valley Live/test.dat").Open())f.Write(new byte[]{0,255,32,13,10,0});
  }
  return s.ToArray();
 }
 static void Main(string[] args){
  D.CheckArchitecture(true,9);deny(()=>D.CheckArchitecture(false,0));deny(()=>D.CheckArchitecture(true,12));
  foreach(var version in new[]{"1.1.0","1.3.12"}){
   byte[] b=Zip(version);
   string m=Meta(version,b);
   var a=D.Select(Encoding.UTF8.GetBytes(m),out string v);
   ok(v==version);
   using var output=new MemoryStream();
   void transmit(byte[] body){D.Copy(new MemoryStream(body),output,a,Stopwatch.StartNew());}
   transmit(b);ok(b.SequenceEqual(output.ToArray()));
   string zip=Path.Combine(args[0],v+".zip");File.WriteAllBytes(zip,b);
   D.Extract(output,zip+".dir",v);
   ok(File.Exists(Path.Combine(zip+".dir","Radio Valley Live","test.dat")));
   deny(()=>D.Extract(output,zip+".wrong","1.2.0"));
   deny(()=>transmit(b.Skip(1).ToArray()));deny(()=>transmit(b.Concat(new byte[]{1}).ToArray()));
   b[0]^=1;deny(()=>transmit(b));
   foreach(var wrong in new[]{m.Replace("false","true"),m.Replace("\"draft\":false,",""),m.Replace("v"+v,"v"+v+"-rc"),m.Replace("Windows-x64","Windows-ARM64"),m.Replace("/download/v"+v,"/download/v1.0"),m.Replace("uploaded","pending"),m.Replace("sha256:","missing:"),m.Replace("github.com","example.invalid"),m.Replace("{\"name\":\"Linux.run\"","{\"name\":\""+a.name+"\"")})
    deny(()=>D.Select(Encoding.UTF8.GetBytes(wrong),out _));
  }
  string cdn="https://release-assets.githubusercontent.com/github-production-release-asset/123/1234-abcd?signature=fixture";
  ok(D.Delivery(cdn).Scheme=="https");deny(()=>D.Delivery(cdn.Replace("https:","http:")));deny(()=>D.Delivery("https://example.invalid/file.zip"));
  ok(D.Failure(429).Contains("limit")&&D.Failure(403).Contains("limit")&&D.Failure(0).Contains("Internet")&&D.Failure(404).Contains("unavailable"));
  if(args.Length==2){
   var b=File.ReadAllBytes(args[1]);var a=D.Select(Encoding.UTF8.GetBytes(Meta("1.1.0",b)),out string v);
   D.Copy(new MemoryStream(b),Stream.Null,a,Stopwatch.StartNew());
   D.Extract(new MemoryStream(b),Path.Combine(args[0],"actual"),v);ok(true);
  }
  Console.WriteLine("PASS "+n+" offline release, binary integrity and archive checks");
 }
}
