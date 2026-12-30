#pragma once
#include "CoreMinimal.h"
#include "Misc/App.h"
#include "HAL/IConsoleManager.h"
#include "DLSSLibrary.h"
#include "StreamlineLibraryDLSSG.h"
#include "StreamlineLibraryReflex.h"

DEFINE_LOG_CATEGORY_STATIC(LogSakiPresent, Log, All);

// One instance per local game view. Call exactly once per game tick, after initialization.
// This observer deliberately never changes a CVar or selects a GPU mode.
struct FSakiPresentMeter
{
    void Sample()
    {
        check(IsInGameThread());
        const double Now = FPlatformTime::Seconds();
        if (Started < 0.0)
        {
            Started = Now;
            return;
        }
        float Rate = 0.0f;
        int32 Presented = 0;
        UStreamlineLibraryDLSSG::GetDLSSGFrameTiming(Rate, Presented);
        static const auto* Pct = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
        const float Scale = Pct ? Pct->GetFloat() : 0.0f;
        const int32 Mode = int32(UStreamlineLibraryDLSSG::GetDLSSGMode());
        const bool SR = UDLSSLibrary::IsDLSSEnabled();
        const bool Focus = FApp::HasFocus();
        ++Serial;
        // Do not mix targets, toggles or lost-focus frames into one interval.
        if (Count && (LastMode != Mode || LastSR != SR || LastScale != Scale || LastFocus != Focus))
        {
            Reset(Now);
            return;
        }
        LastMode = Mode;
        LastSR = SR;
        LastScale = Scale;
        LastFocus = Focus;
        ++Count;
        Sum += Presented;
        Multiple += Presented > 1 ? 1 : 0;
        Uniform &= FirstPresented < 0 || FirstPresented == Presented;
        FirstPresented = Presented;
        const double Seconds = Now - Started;
        if (Seconds < 1.0) return;
        UE_LOG(LogSakiPresent, Display,
            TEXT("Tick=%d SR=%d pct=%.3f FG=%d presents=%d engineHz=%.2f slHz=%.2f ")
            TEXT("Reflex=%d focus=%d ticks=%d fgTicks=%d frames=%d uniform=%d"),
            Serial, int32(SR), Scale, Mode, Presented, Count / Seconds, Rate,
            int32(UStreamlineLibraryReflex::GetReflexMode()), int32(Focus),
            Count, Multiple, Sum, int32(Uniform));
        Reset(Now);
    }

private:
    void Reset(double Now)
    {
        Count = Sum = Multiple = 0;
        FirstPresented = -1;
        Uniform = true;
        Started = Now;
    }

    double Started = -1.0;
    int32 Count = 0, Serial = 0, Sum = 0, Multiple = 0, FirstPresented = -1, LastMode = 0;
    float LastScale = 0.0f;
    bool LastFocus = false, LastSR = false, Uniform = true;
};
