#include <Arduino_RouterBridge.h>
#include <Arduino_LED_Matrix.h>

Arduino_LED_Matrix matrix;
uint8_t pixels[104];
uint32_t lastRx=0, lastDraw=0;
bool linked=false;
int lamp=0;
int mood=0, phase=0;

// 13 x 8 original cat. Leftmost pixel is bit 12.
const uint16_t outline[8]={
  0b0010000000100,
  0b0011000001100,
  0b0010111110100,
  0b0100000000010,
  0b0100000000010,
  0b0100000000010,
  0b0010000000100,
  0b0001111111000
};
void dot(int x,int y){ pixels[y*13+x]=1; }

void paint(int emotion,int step){
  uint32_t now=millis();

  lastDraw=now;

  // Mood 6 is reserved for the local link warning. Map celebration to 7.
  if(emotion==7){
    const uint8_t lift[8]={0,1,2,3,3,2,1,0};
    const uint16_t cat[5]={
      0b0010000000100,
      0b0011111111100,
      0b0100100010010,
      0b0101010101010,
      0b0011111111100
    };
    int top=3-lift[step%8];
    for(int y=0;y<8;y++)
      for(int x=0;x<13;x++)
        pixels[y*13+x]=(y>=top && y<top+5) ? ((cat[y-top]>>(12-x))&1) : 0;
    if(top==0){dot(0,5);dot(12,5);dot(1,6);dot(11,6);}
    matrix.draw(pixels);
    return;
  }
  for(int y=0;y<8;y++)
    for(int x=0;x<13;x++) pixels[y*13+x]=(outline[y]>>(12-x))&1;
  for(int x=4;x<=8;x+=4){
    dot(x,4);
    if(emotion==3 || step==0) dot(x-1,4);
    else if(emotion==2){ dot(x,3); dot(x-1,4); dot(x+1,4); }
    else if(emotion==5){ dot(x-1,3); dot(x+1,3); dot(x-1,5); dot(x+1,5); }
    else dot(x,3);
  }
  dot(6,5);
  if(emotion==1){dot(5,5);dot(7,5);dot(6,6);}
  if(emotion==2 || emotion==0){dot(5,6);dot(7,6);}
  if(emotion==4) dot(12,2+step%5);
  if(emotion==6){dot(6,0);dot(6,1);}
  // A moving dot makes a frozen frame easy to spot.
  dot(0,step<8?step:14-step);
  matrix.draw(pixels);
}


// RGB3 is active low. Bit mask: R=4, G=2, B=1.
void statusLight(int id,uint32_t now){
  static int prev=-1;
  const int cycle[]={4,6,2,3,1,5};
  int mask=id==1?2:id==2?1:id==3?6:id==4?cycle[(now/650)%6]:id==5?4:0;
  if(mask==prev) return;
  prev=mask;
  digitalWrite(LED3_R,(mask&4)?LOW:HIGH);
  digitalWrite(LED3_G,(mask&2)?LOW:HIGH);
  digitalWrite(LED3_B,(mask&1)?LOW:HIGH);
}

// Tens encode timer state, units encode cat expression.
int petTick(int value){
  if(value<0 || value>56 || value%10>6) return -1;
  lamp=value/10;
  int incoming=value%10;
  if(incoming==6) incoming=7;
  if(!linked || incoming!=mood || millis()-lastRx>=3000){
    phase=0;
    paint(incoming,phase);
  }
  mood=incoming;
  linked=true;
  lastRx=millis();
  return value;
}
void setup(){
  pinMode(LED3_R,OUTPUT);
  pinMode(LED3_G,OUTPUT);
  pinMode(LED3_B,OUTPUT);
  statusLight(0,0);
  matrix.begin();
  matrix.setGrayscaleBits(1);
  paint(3,0);
  Bridge.begin();
  Bridge.provide_safe("pet_plus",petTick);
}
void loop(){
  uint32_t now=millis();
  bool missing=!linked || now-lastRx>=3000;
  statusLight(missing?0:lamp,now);
  int current=missing?6:mood;
  if(now-lastDraw>=(current==7?125u:200u)){
    phase=(phase+1)%(current==7?8:15);
    paint(current,phase);
  }
  delay(2);
}
