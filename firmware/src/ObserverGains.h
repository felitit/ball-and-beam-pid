// OTOMATIK URETILDI: tools/design_tof_observer.py (ballbeam/observer_gains.py ile ayni sayilar). Elle degistirmeyin.
#pragma once

namespace bb {
constexpr int kObsDelayTicks = 3;
constexpr int kObsN = 6;  // [x, v, phi, x(k-1) .. x(k-D)]
constexpr float kObsGateMm = 80.0f;
constexpr float kWireGateMm = 50.0f;
constexpr int kWireReacquireTicks = 10;
constexpr float kObsAd[9] = {1.0f, 0.009999999776482582f, 0.0007626775186508894f, 0.0f, 1.0f, 0.14841479063034058f, 0.0f, 0.0f, 0.8464817404747009f};
constexpr float kObsBd[3] = {4.295283360988833e-05f, 0.012711292132735252f, 0.15351827442646027f};
constexpr float kTofGain[6] = {0.3772333562374115f, 2.0038323402404785f, -0.0f, 0.35719504952430725f, 0.3371567130088806f, 0.317118376493454f};
constexpr float kFusionGainWire[6] = {0.13662415742874146f, 0.733391523361206f, 0.0f, 0.12929758429527283f, 0.12201406061649323f, 0.11481179296970367f};
constexpr float kFusionGainBoth[12] = {0.008964180015027523f, 0.03845295310020447f, 0.0f, 0.008579574525356293f, 0.008194445632398129f, 0.007807946763932705f, 0.13606812059879303f, 0.7306205034255981f, 0.0f, 0.12876926362514496f, 0.1215134933590889f, 0.11433903872966766f};  // once ToF sutunu (kObsN), sonra tel sutunu
}  // namespace bb
