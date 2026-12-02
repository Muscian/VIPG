#include "VisionDeck.fxh"
VD_PARAM(SourceRect,3); VD_PARAM(DestRect,4);
VD_PARAM(SelectionRect,11);
float4 Magnify(float4 pos : SV_Position, float2 uv : TEXCOORD0) : SV_Target {
    if (SelectionRect.z>0) {
        if (!inside(uv,SelectionRect)) return float4(0,0,0,1);
        float2 local = uv-SelectionRect.xy;
        float2 distancePx = min(local,SelectionRect.zw-local)*float2(BUFFER_WIDTH,BUFFER_HEIGHT);
        if (min(distancePx.x,distancePx.y)<6) {
            float along = distancePx.x<distancePx.y ? pos.y : pos.x;
            float dash = step(0.5,frac(along/24.0));
            return float4(dash,dash,dash,1);
        }
        return tex2D(VDSampler,uv);
    }
    if (VDLayout.w>0.5) return tex2D(VDSampler,SourceRect.xy+uv*SourceRect.zw);
    if (VDMaster.x<0.5) return tex2D(VDSampler,uv);
    if (VDLayout.y<0.5 || !inside(uv,DestRect)) return tex2D(VDSampler,uv);
    float2 localUV=(uv-DestRect.xy)/DestRect.zw;
    float2 distancePx=min(localUV,1.0-localUV)*DestRect.zw*float2(BUFFER_WIDTH,BUFFER_HEIGHT);
    float border=min(distancePx.x,distancePx.y);
    if (border<2) return float4(0,0,0,1);
    if (border<4) return float4(1,1,1,1);
    float2 view=min(SourceRect.zw,DestRect.zw/max(1.0,VDLayout.z));
    return tex2D(VDSampler,SourceRect.xy+0.5*SourceRect.zw+(localUV-0.5)*view);
}
#ifndef VD_COMPOSITOR
technique MagnifierPiP { pass { VertexShader=VDVertex; PixelShader=Magnify; } }
#endif
