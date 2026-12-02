#include "VisionDeck.fxh"
float lightAt(float2 uv, float2 delta) {
    return luminance(tex2D(VDSampler,uv+delta*float2(BUFFER_RCP_WIDTH,BUFFER_RCP_HEIGHT)).rgb);
}
float3 daltonize(float3 c,float mode) {
    float3 simulated=c;
    if (mode==1) simulated=float3(dot(c,float3(0.152,1.053,-0.205)),dot(c,float3(0.115,0.786,0.099)),dot(c,float3(-0.004,-0.048,1.052)));
    if (mode==2) simulated=float3(dot(c,float3(0.367,0.861,-0.228)),dot(c,float3(0.280,0.673,0.047)),dot(c,float3(-0.012,0.043,0.969)));
    if (mode==3) simulated=float3(dot(c,float3(1.256,-0.077,-0.179)),dot(c,float3(-0.078,0.931,0.147)),dot(c,float3(0.005,0.691,0.304)));
    float3 e=c-simulated;
    return saturate(c+(mode==3 ? float3(e.r+0.7*e.b,e.g+0.7*e.b,0) : float3(0,e.g+0.7*e.r,e.b+0.7*e.r)));
}
float4 Smart(float4 pos : SV_Position, float2 uv : TEXCOORD0) : SV_Target {
    float4 c=tex2D(VDSampler,uv);
    if (VDMaster.x<0.5) return c;
    float3 rgb=adjust(c.rgb,VDMaster.y,VDMaster.z,VDMaster.w);
    if (VDDetail.z>0.5) rgb=daltonize(rgb,VDDetail.z);
    if (VDDetail.x>0) {
        float n=lightAt(uv,float2(0,-1)), s=lightAt(uv,float2(0,1)), w=lightAt(uv,float2(-1,0)), e=lightAt(uv,float2(1,0));
        float edge=abs(n+s+w+e-4*luminance(c.rgb));
        if (VDDetail.y<0.5) {
            float nw=lightAt(uv,float2(-1,-1)), ne=lightAt(uv,float2(1,-1)), sw=lightAt(uv,float2(-1,1)), se=lightAt(uv,float2(1,1));
            edge=length(float2(ne+2*e+se-nw-2*w-sw,sw+2*s+se-nw-2*n-ne));
        }
        rgb=lerp(rgb,float3(1,1,1),saturate(edge*VDDetail.x));
    }
    return float4(rgb,c.a);
}
#ifndef VD_COMPOSITOR
technique SmartContrastAndEdges { pass { VertexShader=VDVertex; PixelShader=Smart; } }
#endif
