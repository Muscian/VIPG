VD_PARAM(FilterCount,12);
#define VD_FILTER(n,rectSlot,firstSlot,secondSlot) \
    VD_PARAM(FilterRect##n,rectSlot); \
    VD_PARAM(FilterA##n,firstSlot); \
    VD_PARAM(FilterB##n,secondSlot)
VD_FILTER(0,13,14,15);
VD_FILTER(1,16,17,18);
VD_FILTER(2,19,20,21);
VD_FILTER(3,22,23,24);
VD_FILTER(4,25,26,27);
VD_FILTER(5,28,29,30);
VD_FILTER(6,31,32,33);
VD_FILTER(7,34,35,36);

float toneCurve(float value, float gamma, float contrast) {
    float warped = pow(saturate(value),1.0/gamma);
    float distance = warped-0.5;
    return 0.5+contrast*distance/(1.0+2.0*abs(distance)*(contrast-1.0));
}

float3 regionalTone(float3 rgb, float4 a, float4 b) {
    float y = luminance(rgb);
    float target = y;
    if (y<a.y) target = a.y*toneCurve(y/a.y,a.w,b.y);
    if (y>a.z) target = a.z+(1.0-a.z)*toneCurve((y-a.z)/(1.0-a.z),b.x,b.z);
    if (target==y) return rgb;
    return withLuminance(rgb-y,target);
}

float regionalLight(float2 uv, float2 delta, float4 rect) {
    float2 pixel = float2(BUFFER_RCP_WIDTH,BUFFER_RCP_HEIGHT);
    float2 inset = min(pixel*0.5,rect.zw*0.5);
    float2 sampleUV = clamp(uv+delta*pixel,rect.xy+inset,rect.xy+rect.zw-inset);
    return luminance(tex2Dlod(VDSampler,float4(sampleUV,0,0)).rgb);
}

float3 regionalEdge(float3 rgb, float2 uv, float4 rect, float4 a, float4 b) {
    if (a.y<=0.0) return rgb;
    float r = a.w;
    float n = regionalLight(uv,float2(0,-r),rect);
    float s = regionalLight(uv,float2(0,r),rect);
    float w = regionalLight(uv,float2(-r,0),rect);
    float e = regionalLight(uv,float2(r,0),rect);
    float edge;
    if (b.x>=2.0) {
        edge = abs(n+s+w+e-4.0*regionalLight(uv,float2(0,0),rect))*0.25;
    } else {
        float nw = regionalLight(uv,float2(-r,-r),rect);
        float ne = regionalLight(uv,float2(r,-r),rect);
        float sw = regionalLight(uv,float2(-r,r),rect);
        float se = regionalLight(uv,float2(r,r),rect);
        float axis = b.x>=1.0 ? 10.0 : 2.0;
        float diagonal = b.x>=1.0 ? 3.0 : 1.0;
        float gx = axis*(e-w)+diagonal*(ne+se-nw-sw);
        float gy = axis*(s-n)+diagonal*(sw+se-nw-ne);
        edge = length(float2(gx,gy))/((axis+2.0*diagonal)*1.414214);
    }
    float amount = saturate((edge-a.z)/(1.0-a.z))*a.y;
    float ink = 1.0-b.y;
    return lerp(rgb,float3(ink,ink,ink),amount);
}

float3 regionalGlare(float3 rgb, float2 uv, float4 rect, float4 a, float4 b) {
    if (b.x<=0.0) return rgb;
    float r = a.w*0.707107;
    float background = 0.25*(
        regionalLight(uv,float2(-r,-r),rect)+regionalLight(uv,float2(r,-r),rect)
        +regionalLight(uv,float2(-r,r),rect)+regionalLight(uv,float2(r,r),rect));
    float amount = smoothstep(a.y-a.z,a.y,background)*b.x;
    if (amount<=0.0) return rgb;
    float y = luminance(rgb);
    float negative = lerp(0.025,b.y,1.0-y);
    return withLuminance(rgb-y,lerp(y,negative,amount));
}

float3 regionalFilter(float3 rgb, float2 uv, float4 rect, float4 a, float4 b) {
    if (!inside(uv,rect)) return rgb;
    if (a.x==1.0) return regionalTone(rgb,a,b);
    if (a.x==2.0) return regionalEdge(rgb,uv,rect,a,b);
    return regionalGlare(rgb,uv,rect,a,b);
}

#define VD_APPLY(n) if (FilterCount.x>n) rgb = regionalFilter(rgb,uv,FilterRect##n,FilterA##n,FilterB##n)
float3 regionalFilters(float3 rgb, float2 uv) {
    VD_APPLY(0);
    VD_APPLY(1);
    VD_APPLY(2);
    VD_APPLY(3);
    VD_APPLY(4);
    VD_APPLY(5);
    VD_APPLY(6);
    VD_APPLY(7);
    return rgb;
}
