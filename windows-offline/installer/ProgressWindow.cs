using System;
using System.Drawing;
using System.Windows.Forms;

internal sealed class ProgressWindow : Form {
    internal readonly Label tvStep,tvDetail;

    internal ProgressWindow(string title,string detail,Icon icon) {

                Text="Radio Valley Live · Setup"; Icon=icon??SystemIcons.Application;
                FormBorderStyle=FormBorderStyle.FixedDialog; StartPosition=FormStartPosition.CenterScreen;
                MinimizeBox=true; MaximizeBox=false; AutoScaleMode=AutoScaleMode.Dpi;
                AutoScaleDimensions=new SizeF(96,96); AutoSize=true; AutoSizeMode=AutoSizeMode.GrowAndShrink;
                BackColor=Color.FromArgb(16,31,46); ForeColor=Color.White; Padding=new Padding(18);

            var layout=new TableLayoutPanel { ColumnCount=1, AutoSize=true, AutoSizeMode=AutoSizeMode.GrowAndShrink, Dock=DockStyle.Fill };
            tvStep=new Label { AutoSize=true, MaximumSize=new Size(390,0), ForeColor=Color.FromArgb(141,215,255),
                Text=title, Margin=new Padding(3,0,3,10) };
            tvDetail=new Label { AutoSize=true, MaximumSize=new Size(390,0), Margin=new Padding(3,0,3,12),
                Text=detail };
            layout.Controls.Add(tvStep);
            layout.Controls.Add(tvDetail);
            layout.Controls.Add(new ProgressBar { Style=ProgressBarStyle.Marquee, MarqueeAnimationSpeed=35, Width=382, Height=8 });
            layout.Controls.Add(new Label { AutoSize=true, MaximumSize=new Size(390,0), Margin=new Padding(3,10,3,0),
                Text="This window closes automatically. You can minimize it while you wait." });
            Controls.Add(layout);

        FormClosing+=delegate(object sender,FormClosingEventArgs e){
            if(e.CloseReason==CloseReason.UserClosing){e.Cancel=true;WindowState=FormWindowState.Minimized;}
        };
    }

    internal void Stage(string title,string detail) {
        tvStep.Text=title;
        tvDetail.Text=detail;
        Refresh();
    }
}
