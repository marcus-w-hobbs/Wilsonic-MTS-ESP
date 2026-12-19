/*
 ==============================================================================

 CPSTuningBase+keyboard.cpp
 Created: 19 Dec 2026
 Author:  Marcus W. Hobbs

 ==============================================================================
 */

// Prototype for issue #108: draws a CPS tuning as a generalized keyboard of
// hexagons, laid out by a harmonic template (HarmonicTemplate.h). Erv Wilson's
// idea, in the formulation of Naren Ratan's "Another look at Wilson's keyboard
// mapping system" (Xenharmonikon, May 2026).
//
// Nothing here touches the tuning itself or APVTS. The keyboard is found and
// drawn from paint(), on the message thread, and the search for it runs on a
// background thread because it can take up to about a second.

#include "CPSTuningBase.h"
#include "HarmonicTemplate.h"
#include "WilsonicProcessor.h"
#include <future>
#include <map>

struct CPSTuningBase::KeyboardCache
{
    using Found = std::pair<HarmonicTemplate::Scale, HarmonicTemplate::Choice>;
    std::vector<long long> key;         // the scale the keyboard below is for
    bool ready = false;
    HarmonicTemplate::Scale scale;
    HarmonicTemplate::Choice choice;
    std::vector<long long> pendingKey;  // the scale being searched for
    std::future<Found> pending;
};

void CPSTuningBase::setKeyboardDisplay(bool shouldDisplay) {
    const ScopedLock sl(_lock);
    _keyboardDisplay = shouldDisplay;
}

bool CPSTuningBase::getKeyboardDisplay() {
    return _keyboardDisplay;
}

void CPSTuningBase::_paintKeyboard(WilsonicProcessor& processor, Graphics& g, Rectangle<int> bounds) {
    auto& skin = processor.getAppSkin();
    g.fillAll(skin.getBgColor());
    const ScopedLock sl(_lock);

    // every note loses its touch point; the notes drawn below get a new one
    for(unsigned long nn = 0; nn < WilsonicProcessorConstants::numMidiNotes; nn++) {
        auto const mt = microtoneAtNoteNumber(nn);
        if(mt != nullptr) {
            mt->setTouchPointPath(Path());
        }
    }

    auto message = [&](const String& text) {
        g.setColour(Colours::white);
        g.setFont(Font(FontOptions(16.f)));
        g.drawFittedText(text, bounds.reduced(20), Justification::centred, 6);
    };

    if(getNPOOverrideEnable()) {
        message("Can't draw the keyboard because\nNPO Override is enabled.");
        return;
    }

    // seeds by letter, as whole numbers
    std::map<char, long long> seeds;
    auto letters = getMasterSet();
    auto const common = getCommonTones();
    letters.insert(letters.end(), common.begin(), common.end());
    for(auto const& s : letters) {
        if(s == nullptr || s->getShortDescriptionText().size() != 1) {
            message("Can't draw the keyboard for this tuning.");
            return;
        }
        auto const f = s->getFrequencyValue();
        auto const whole = std::round(f);
        if(whole < 1.f || whole > 1000000.f || std::fabs(f - whole) > 0.0001f) {
            message("The keyboard needs whole-number seeds.\n\nA harmonic template gives a key to each prime harmonic,\nso a seed like " + String(f, 3) + " has no place on it.");
            return;
        }
        seeds[s->getShortDescriptionText()[0]] = static_cast<long long>(whole);
    }

    // each note's ratio, from its degree name (the letters of its seeds)
    struct Note {
        unsigned long nn;
        Microtone* mt;
        HarmonicTemplate::Ratio ratio;
    };
    std::vector<Note> notes;
    std::vector<HarmonicTemplate::Ratio> tones;
    for(unsigned long nn = 0; nn < WilsonicProcessorConstants::numMidiNotes; nn++) {
        auto const mt = microtoneAtNoteNumber(nn).get();
        if(mt == nullptr) {
            continue;
        }
        auto name = mt->getDegreeName();
        name = name.substr(0, name.find('|')); // equal products share a degree
        long long product = 1;
        bool known = ! name.empty();
        for(char c : name) {
            auto const seed = seeds.find(c);
            if(seed == seeds.end() || product > (1LL << 40)) {
                known = false;
                break;
            }
            product *= seed->second;
        }
        auto const ratio = HarmonicTemplate::reduceOctave({product, 1});
        if(known) { // the letters must give the pitch the tuning has
            auto const p = std::log2(static_cast<double>(ratio.num) / static_cast<double>(ratio.den));
            auto d = std::fabs(p - static_cast<double>(mt->getPitchValue01()));
            d = jmin(d, 1.0 - d);
            known = d < 0.001;
        }
        if(! known) {
            message("Can't draw the keyboard for this tuning.");
            return;
        }
        notes.push_back({nn, mt, ratio});
        tones.push_back(ratio);
    }
    if(notes.empty()) {
        return;
    }

    // the keyboard for this scale: cached, or being searched for
    std::vector<long long> key;
    {
        auto const s = HarmonicTemplate::makeScale(tones);
        for(auto const& p : s.points) {
            key.push_back(p.num);
            key.push_back(p.den);
        }
        key.push_back(s.low.num);
        key.push_back(s.low.den);
    }
    if(_keyboardCache == nullptr) {
        _keyboardCache = make_shared<KeyboardCache>();
    }
    auto& cache = *_keyboardCache;
    if(cache.pending.valid()
       && cache.pending.wait_for(std::chrono::seconds(0)) == std::future_status::ready) {
        auto found = cache.pending.get();
        cache.key = cache.pendingKey;
        cache.scale = std::move(found.first);
        cache.choice = std::move(found.second);
        cache.ready = true;
    }
    if(! cache.ready || cache.key != key) {
        if(! cache.pending.valid()) { // one search at a time; the newest scale is next
            cache.pendingKey = key;
            cache.pending = std::async(std::launch::async, [tones]() {
                auto scale = HarmonicTemplate::makeScale(tones);
                auto choice = HarmonicTemplate::chooseKeyboard(scale);
                return KeyboardCache::Found(std::move(scale), std::move(choice));
            });
        }
        message("Finding the keyboard...");
        return;
    }
    if(! cache.choice.found) {
        message("No keyboard obeys the rule for these seeds:\n3/2 and 2/1 as a basis, and every tone within 13 cents of a pitch grid.");
        return;
    }
    auto const& scale = cache.scale;
    auto const& keyboard = cache.choice.keyboard;

    // which tones the processor's tuning has (a subset lights up, the rest dim)
    auto const appTuning = processor.getAppTuningModel()->getTuning();
    auto const isAppTuning = appTuning.get() == this;
    auto ppa = appTuning->getProcessedArray();
    auto inAppTuning = [&](float p01) {
        if(isAppTuning) {
            return true;
        }
        for(unsigned long i = 0; i < ppa.count(); i++) {
            auto d = std::fabs(p01 - ppa.microtoneAtIndex(i)->getPitchValue01());
            d = jmin(d, 1.f - d);
            if(d <= 0.001f) {
                return true;
            }
        }
        return false;
    };

    // three octaves around middle C, each tone on its key. Hexagon centres in
    // units of the hexagon's radius, with the neighbours TuningImp's Gral view
    // has: x goes down and right, y goes up and right.
    struct Hex {
        Note note;
        Point<float> centre;
        bool isLowest;
    };
    std::vector<Hex> hexes;
    constexpr float root3 = 1.7320508f;
    auto unit = [root3](float x, float y) {
        return Point<float>(1.5f * (x + y), 0.5f * root3 * (x - y));
    };
    auto const octave = unit(static_cast<float>(keyboard.octave.x), static_cast<float>(keyboard.octave.y));
    auto const turn = -std::atan2(octave.y, octave.x); // the octave runs left to right
    auto const rotation = AffineTransform::rotation(turn);
    for(auto const& n : notes) {
        auto const reg = n.mt->getMidiRegister();
        if(reg < -1 || reg > 1) {
            continue;
        }
        // the keyboard is laid out from the scale's lowest tone. Both are
        // an odd number over a power of two, so the odd parts give the interval.
        HarmonicTemplate::Key k;
        auto const fromLowest = HarmonicTemplate::reduceOctave({n.ratio.num, scale.low.num});
        if(! HarmonicTemplate::keyOf(scale, keyboard, fromLowest, k)) {
            continue;
        }
        auto const c = unit(static_cast<float>(k.x + reg * keyboard.octave.x),
                            static_cast<float>(k.y + reg * keyboard.octave.y));
        auto const isLowest = n.ratio.num == scale.low.num && n.ratio.den == scale.low.den;
        hexes.push_back({n, c.transformedBy(rotation), isLowest});
    }
    if(hexes.empty()) {
        return;
    }
    auto minX = hexes[0].centre.x, maxX = minX, minY = hexes[0].centre.y, maxY = minY;
    for(auto const& h : hexes) {
        minX = jmin(minX, h.centre.x); maxX = jmax(maxX, h.centre.x);
        minY = jmin(minY, h.centre.y); maxY = jmax(maxY, h.centre.y);
    }
    auto const captionHeight = 22;
    auto const labelHeight = 64; // CPSElementComponentV2 puts the name and the note count top left
    auto const area = bounds.reduced(8).withTrimmedTop(labelHeight).withTrimmedBottom(captionHeight).toFloat();
    auto const radius = jlimit(4.f, 56.f, jmin(area.getWidth() / (maxX - minX + 2.f),
                                               area.getHeight() / (maxY - minY + 2.f)));
    auto const originX = area.getCentreX() - radius * 0.5f * (minX + maxX);
    auto const originY = area.getCentreY() - radius * 0.5f * (minY + maxY);

    Path hexPath; // flat-topped, radius 1
    for(int i = 0; i < 6; i++) {
        auto const a = MathConstants<float>::pi / 3.f * static_cast<float>(i);
        auto const p = Point<float>(std::cos(a), std::sin(a));
        if(i == 0) hexPath.startNewSubPath(p); else hexPath.lineTo(p);
    }
    hexPath.closeSubPath();

    for(auto const& h : hexes) {
        auto const nn = h.note.nn;
        auto const mt = h.note.mt;
        if(mt->getFilterNote()) {
            continue;
        }

        // is this note sounding?
        bool voice_is_playing = false;
        auto voice_rms = 0.f;
#if JucePlugin_IsSynth
        auto vs = processor.getVoiceStates();
        if(! vs.noVoicesPlaying()) {
            for(unsigned long vsi = 0; vsi < WilsonicProcessorConstants::numVoices; vsi++) {
                auto const v = vs.voiceState[vsi];
                if(v.nn == mt->getMidiNoteNumber()) {
                    voice_is_playing = true;
                    voice_rms = v.rms;
                    break;
                }
            }
        }
#elif JucePlugin_IsMidiEffect
        float const rms = processor.getKeyboardRMSForNN(nn);
        if(rms > 0.f) {
            voice_is_playing = true;
            voice_rms = rms;
        }
#else
        jassertfalse;
#endif

        auto const cx = originX + radius * h.centre.x;
        auto const cy = originY + radius * h.centre.y;
        auto const transform = AffineTransform::rotation(turn).scaled(0.94f * radius).translated(cx, cy);
        auto touch = hexPath;
        touch.applyTransform(transform);
        mt->setTouchPointPath(touch); // what makes nnForDeviceSpace work

        auto const p01 = mt->getPitchValue01();
        auto const lit = inAppTuning(p01);
        auto const c_delta = voice_is_playing ? 12.f * voice_rms : (lit ? -2.f : -4.5f);
        g.setColour(processor.getAppTuningModel()->colorForPitch01(p01, 1.f, c_delta));
        g.fillPath(touch);
        if(h.isLowest) {
            g.setColour(Colours::white);
            g.strokePath(touch, PathStrokeType(voice_is_playing ? 3.f * (1.f + voice_rms) : 3.f));
        } else {
            g.setColour(voice_is_playing ? Colours::grey.brighter(voice_rms) : Colours::grey);
            g.strokePath(touch, PathStrokeType(voice_is_playing ? 1.5f * (1.f + 2.f * voice_rms) : 1.5f));
        }

        // seed letters, and the ratio when there is room
        if(radius >= 11.f) {
            auto const fontHeight = jlimit(8.f, 15.f, 0.44f * radius);
            g.setFont(Font(FontOptions(fontHeight)));
            g.setColour(Colours::black);
            auto const twoLines = radius >= 20.f;
            auto const box = Rectangle<float>(cx - 0.85f * radius, cy - fontHeight * (twoLines ? 1.05f : 0.5f),
                                              1.7f * radius, fontHeight);
            auto name = mt->getDegreeName();
            g.drawText(String(name.substr(0, name.find('|'))), box, Justification::centred, false);
            if(twoLines) {
                auto const ratio = String(h.note.ratio.num) + "/" + String(h.note.ratio.den);
                g.drawText(ratio, box.translated(0.f, 1.1f * fontHeight), Justification::centred, false);
            }
        }
    }

    // the template, so a layout can be checked against the research
    String caption = "Harmonic template: ";
    for(size_t i = 0; i < scale.harmonics.size() && i < keyboard.templ.size(); i++) {
        caption += String(scale.harmonics[i].num) + "/" + String(scale.harmonics[i].den)
                 + " (" + String(keyboard.templ[i].x) + "," + String(keyboard.templ[i].y) + ")  ";
    }
    caption += " box " + String(keyboard.width) + " x " + String(keyboard.height)
             + (keyboard.fitsSurface ? "" : " (does not fit 16 x 8)");
    g.setColour(Colours::white);
    g.setFont(Font(FontOptions(13.f)));
    g.drawFittedText(caption, bounds.reduced(8).removeFromBottom(captionHeight), Justification::bottomLeft, 1);
}
