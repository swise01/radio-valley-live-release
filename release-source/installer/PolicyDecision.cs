using System;
internal static class PolicyDecision {
 internal static int Run(bool approve,Func<int> inspect,Func<int> elevate,Func<bool> reportAndWait){
  int state=inspect();
  if(state==40){
   do {
    if(!reportAndWait())return -1;
    state=inspect();
   }while(state==40);
   return state==41?45:state;
  }
  if(state!=41 && state!=44)return state;
  return approve?elevate():42;
 }
 internal static int WindowsError(int code){return code==1223?47:code==1260?43:42;}
}
