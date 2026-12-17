using System;
internal sealed class SetupLayout {
 internal readonly int top,bottom,gap,p,bh,bw,installX,cancelX,side,textX,badge,captionX;
 internal static int Pixels(int n,int dpi){return (int)Math.Round(n*dpi/96.0);}
 internal SetupLayout(int w,int h,int dpi,int line,int label) {
  int Px(int n)=>Pixels(n,dpi);
  gap=Px(10);p=Px(18);bh=Math.Max(Px(36),line+Px(14));bw=Math.Max(Px(105),label+Px(32));
  top=Math.Min(Px(130),h/3);bottom=h-bh-2*gap;
  cancelX=w-p-bw;installX=cancelX-gap-bw;
  side=Math.Min(top*2/3,w/7);textX=Px(32)+side;badge=Px(40);captionX=textX+badge+Px(8);
 }
}
