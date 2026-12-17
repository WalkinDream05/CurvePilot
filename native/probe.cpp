#include "channel.hpp"
#include <cstdio>
static cp::FrameReader reader;
int main(){
    while(getchar()!=EOF){
        reader.refresh();
        int n=0;
        for(auto p:reader.pixels)if(p&0xFFFFFF)n++;
        printf("%d\n",n);fflush(stdout);
    }
}
