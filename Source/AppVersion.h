/*
  ==============================================================================

    AppVersion.h
    Created: 1 Oct 2021 8:41:23pm
    Author:  Marcus W. Hobbs

  ==============================================================================
*/

#pragma once

#include "version.h"
#include <JuceHeader.h>
#include "WilsonicAppSkin.h"
#include "WilsonicProcessorConstants.h"


class AppVersion
{
public:

    static const string getAppVersion()
    {
        // From: version.h:
        //#define VERSION_MAJOR 0
        //#define VERSION_MINOR 1
        //#define VER_NUM 0.01
        //#define BETA 1
        string retVal = "v";
        retVal += to_string (VER_NUM);
        vector<string> zeros = {"000000", "00000", "0000", "000", "00"};
        for (auto z : zeros)
        {
            WilsonicAppSkin::replaceAll (retVal, z, "");
        }

        if (BETA == 1)
        {
            retVal += ".";
            retVal += "beta";
        }

        return retVal;
    }

    static const int getVersionHint()
    {
        int const hint_int = VERSION_HINT;

        return hint_int;
    }
    
    static const String getAppName()
    {
        return String(WilsonicProcessorConstants::identifier);
    }

    // year this translation unit was compiled, for the copyright line.
    // __DATE__ is "Mmm dd yyyy", so the year is the last four characters.
    // A clean release build stamps the build year; honours SOURCE_DATE_EPOCH
    // under clang/gcc for reproducible builds.
    static const String getCopyrightYear()
    {
        static constexpr char buildDate[] = __DATE__;
        static_assert (sizeof (buildDate) == 12, "__DATE__ is expected to be 'Mmm dd yyyy'");
        return String (buildDate + 7, 4);
    }

    static const String getDocumentationURL()
    {
        return String ("https://wilsonic.co/documentation/documentation-mts-esp/");
    }

    // project repository (written into exported tuning files as the LINK directive)
    static const String getProjectURL()
    {
        return String ("https://github.com/marcus-w-hobbs/Wilsonic-MTS-ESP");
    }
};
