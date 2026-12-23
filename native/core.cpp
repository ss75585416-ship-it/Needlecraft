// Allocation-free C++17. Width, height and output capacities are provided by Python.
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif
int rnd(double v){return (int)(v<0?v-.5:v+.5);}
int absval(int n){return n<0?-n:n;}
int high(int i,int j){return i>j?i:j;}
int sq(int n){return n*n;}
int cost(const int*a,const int*b){return sq(a[0]-b[0])+sq(a[1]-b[1]);}
API int within(const unsigned char*m,int w,int h,double a,double b,double x,double y){
 if(!m||w<1||h<1||w>4096||h>4096||!(a>=0&&a<w&&b>=0&&b<h&&x>=0&&x<w&&y>=0&&y<h))return 0;
 int n=high(absval(rnd(2*(x-a))),absval(rnd(2*(y-b))))+1;
 for(int j=0;j<=n;j++){
    int u=rnd(a+(x-a)*j/n),v=rnd(b+(y-b)*j/n);
    if(u<0||u>=w||v<0||v>=h||!m[v*w+u])return 0;
 }
 return 1;
}
// Return ordered runs of foreground pixels, using cumulative fractional pitch.
API int spans(const unsigned char*m,int w,int h,double pitch,int*out,int cap){
 if(!m||!out||w<1||h<1||w>4096||h>4096||!(pitch>=1&&pitch<=64))return -1;
 int first=h,last=-1,count=0;
 for(int y=0;y<h;y++)for(int x=0;x<w;x++)if(m[y*w+x]){
    if(y<first)first=y;
    last=y;break;
 }
 if(last<0)return 0;
 int n=rnd((last-first)/pitch);
 for(int j=0;j<=n;j++){
    int y=n?first+rnd(double(j)*(last-first)/n):(last+first)/2,x=0;
    while(x<w){
       while(x<w&&!m[y*w+x])x++;
       int a=x;
       while(x<w&&m[y*w+x])x++;
       if(x-a<2)continue;
       if(count<cap){
          int *p=out+4*count;
          p[0]=j;p[1]=y;p[2]=a;p[3]=x-1;
       }
       count++;
    }
 }
 return count;
}
// Split a fill row and rotate the split positions with phase.
API int row(double a,double b,double step,double phase,double*out,int cap){
 if(!out||!(step>0&&phase>=0&&phase<1))return -1;
 double dir=b>a?1:-1,L=(b-a)*dir;
 int count=0;
 for(double s=step*(1-phase);s<L-step*.30;s+=step){
    if(s<step*.30)continue;
    if(count>=cap)return -1;
    out[count++]=a+s*dir;
 }
 if(count>=cap)return -1;
 out[count++]=b;return count;
}
// One independent, reversible layer. Endpoints in 0.1 mm units.
API int route(const int*pts,int n,int x,int y,int*out,unsigned char*used){
 if(!pts||!out||!used||n>12000||n<0||x<-5000||x>5000||y<-5000||y>5000)return -1;
 for(int i=0;i<4*n;i++)if(pts[i]<-5000||pts[i]>5000)return -1;
 int start[2]={x,y};const int*pos=start;
 for(int j=0;j<n;j++)used[j]=0;
 for(int i=0;i<n;i++){
    int best=-1,d=2147483647;
    for(int j=0;j<2*n;j++){
       if(used[j/2])continue;
       int v=cost(pos,pts+2*j);
       if(v<d){best=j;d=v;}
    }
    if(best<0)return -1;
    out[i]=best;used[best/2]=1;pos=pts+2*(best^1);
 }
 for(int pass=0;pass<3;pass++)for(int i=0;i+2<n;i++){
    const int*pre=i?pts+2*(out[i-1]^1):start;
    const int*post=pts+2*out[i+2];
    int a=out[i],b=out[i+1];
    int d=cost(pre,pts+a*2),e=cost(post,pts+2*(b^1));
    int f=cost(pre,pts+2*(b^1)),g=cost(post,pts+2*a);
    if(f<=d&&g<=e&&f+g<d+e){out[i]=b^1;out[i+1]=a^1;}
 }
 return n;
}
