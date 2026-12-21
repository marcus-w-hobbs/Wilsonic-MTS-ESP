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
//
// The keys belong to the tuning that is drawn, and the notes they play belong
// to the processor's tuning, which on the Euler Genus page can be a subset of
// what is drawn (or, with Genus Space, its master set). So a key is matched to
// a note of the processor's tuning by pitch and octave, and a key with no such
// note is drawn dim and makes no sound.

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

    // the keys as last painted, for keyboardNoteAt()
    struct Hit {
        Path path;
        int nn;
    };
    std::vector<Hit> hits;
};

void CPSTuningBase::setKeyboardDisplay(bool shouldDisplay) {
    const ScopedLock sl(_lock);
    _keyboardDisplay = shouldDisplay;
    if(! shouldDisplay && _keyboardCache != nullptr) {
        _keyboardCache->hits.clear();
    }
}

bool CPSTuningBase::getKeyboardDisplay() {
    return _keyboardDisplay;
}

void CPSTuningBase::setKeyboardHighlight(shared_ptr<CPSTuningBase> scale) {
    const ScopedLock sl(_lock);
    _keyboardHighlight = scale;
}

int CPSTuningBase::keyboardNoteAt(Point<int> xy) {
    const ScopedLock sl(_lock);
    if(! _keyboardDisplay || _keyboardCache == nullptr) {
        return -1;
    }
    for(auto const& hit : _keyboardCache->hits) {
        if(hit.path.contains(xy.toFloat())) {
            return hit.nn;
        }
    }
    return -1;
}

void CPSTuningBase::_paintKeyboard(WilsonicProcessor& processor, Graphics& g, Rectangle<int> bounds) {
    auto& skin = processor.getAppSkin();
    g.fillAll(skin.getBgColor());
    const ScopedLock sl(_lock);
    if(_keyboardCache == nullptr) {
        _keyboardCache = make_shared<KeyboardCache>();
    }
    auto& cache = *_keyboardCache;
    cache.hits.clear(); // the keys painted below are the only ones that play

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

    // The tones of the keyboard, one per pitch class. Each tone's ratio comes
    // from its name: the letters of its seeds, as in "ACE" for a CPS tone, or
    // "A/C" and "1" for a diamond's.
    struct Tone {
        HarmonicTemplate::Ratio ratio;
        float p01;
        std::string name;
        bool selected;
    };
    auto sameRatio = [](const HarmonicTemplate::Ratio& a, const HarmonicTemplate::Ratio& b) {
        return a.num == b.num && a.den == b.den;
    };
    // adds the tones of one tuning; false when a note has no ratio we can trust
    auto gather = [&](CPSTuningBase* tuning, bool selected, std::vector<Tone>& out) {
        for(unsigned long nn = 0; nn < WilsonicProcessorConstants::numMidiNotes; nn++) {
            auto const mt = tuning->microtoneAtNoteNumber(nn);
            if(mt == nullptr) {
                continue;
            }
            auto name = mt->getDegreeName();
            if(name.empty()) { // a diamond's tones are named only here
                name = mt->getShortDescriptionText();
            }
            name = name.substr(0, name.find('|')); // equal products share a degree
            long long numerator = 1, denominator = 1;
            auto* product = &numerator;
            bool known = ! name.empty();
            for(char c : name) {
                if(c == '/' && product == &numerator) {
                    product = &denominator;
                    continue;
                }
                if(c == '1') {
                    continue;
                }
                auto const seed = seeds.find(c);
                if(seed == seeds.end() || *product > (1LL << 40)) {
                    known = false;
                    break;
                }
                *product *= seed->second;
            }
            if(! known) {
                return false;
            }
            auto const ratio = HarmonicTemplate::reduceOctave({numerator, denominator});
            auto const p = std::log2(static_cast<double>(ratio.num) / static_cast<double>(ratio.den));
            auto d = std::fabs(p - static_cast<double>(mt->getPitchValue01()));
            d = jmin(d, 1.0 - d);
            if(d >= 0.001) { // the letters must give the pitch the tuning has
                return false;
            }
            bool isNew = true;
            for(auto& t : out) {
                if(sameRatio(t.ratio, ratio)) {
                    t.selected = t.selected || selected;
                    isNew = false;
                    break;
                }
            }
            if(isNew) {
                out.push_back({ratio, static_cast<float>(p), name, selected});
            }
        }
        return true;
    };

    // which of this tuning's subsets is selected, if one is. With a highlight
    // (Genus Space) the keys stay this tuning's and the highlight is what is
    // lit, however far below this tuning it is.
    CPSTuningBase* selectedSubset = nullptr;
    auto const highlight = _keyboardHighlight.lock();
    if(highlight != nullptr) {
        selectedSubset = highlight.get() == this ? nullptr : highlight.get();
    } else if(! _isSelected) {
        for(auto const& s : _subsets0) {
            if(s != nullptr && s->getIsSelected()) selectedSubset = s.get();
        }
        for(auto const& s : _subsets1) {
            if(s != nullptr && s->getIsSelected()) selectedSubset = s.get();
        }
    }

    std::vector<Tone> toneList;
    if(isEulerGenusTuningType()) {
        // an Euler genus has no notes of its own: it is all of its CPS together
        for(auto const& s : _subsets0) {
            if(s == nullptr || ! gather(s.get(), s.get() == selectedSubset, toneList)) {
                message("Can't draw the keyboard for this tuning.");
                return;
            }
        }
    } else {
        if(! gather(this, false, toneList)) {
            message("Can't draw the keyboard for this tuning.");
            return;
        }
        // the selected subset's tones are lit; with none (or none we can
        // read) every key is lit
        std::vector<Tone> subsetTones;
        std::vector<HarmonicTemplate::Ratio> selection;
        if(selectedSubset != nullptr && gather(selectedSubset, true, subsetTones)) {
            for(auto const& st : subsetTones) {
                selection.push_back(st.ratio);
            }
        }
        std::vector<HarmonicTemplate::Ratio> keyTones;
        for(auto const& t : toneList) {
            keyTones.push_back(t.ratio);
        }
        auto const lit = HarmonicTemplate::litTones(keyTones, selection);
        for(size_t i = 0; i < toneList.size(); i++) {
            toneList[i].selected = lit[i];
        }
    }
    if(toneList.empty()) {
        return;
    }
    std::vector<HarmonicTemplate::Ratio> tones;
    for(auto const& t : toneList) {
        tones.push_back(t.ratio);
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

    // the note of the processor's tuning each key plays: same pitch, same octave
    constexpr int lowRegister = -1, highRegister = 1; // at most three octaves around middle C
    std::map<std::pair<size_t, int>, int> appNotes;
    auto const appTuning = processor.getAppTuningModel()->getTuning();
    if(appTuning != nullptr) {
        for(unsigned long nn = 0; nn < WilsonicProcessorConstants::numMidiNotes; nn++) {
            auto const mt = appTuning->microtoneAtNoteNumber(nn);
            if(mt == nullptr || mt->getFilterNote()) {
                continue;
            }
            auto const reg = mt->getMidiRegister();
            if(reg < lowRegister || reg > highRegister) {
                continue;
            }
            auto const p01 = mt->getPitchValue01();
            for(size_t i = 0; i < toneList.size(); i++) {
                if(std::fabs(p01 - toneList[i].p01) <= 0.0005f) {
                    appNotes.emplace(std::make_pair(i, reg), static_cast<int>(nn));
                    break;
                }
            }
        }
    }

    // each tone on its key. Hexagon centres in units of the hexagon's radius,
    // with the neighbours TuningImp's Gral view has: x goes down and right,
    // y goes up and right.
    struct Hex {
        size_t tone;
        int nn; // in the processor's tuning, or -1
        Point<float> centre;
        bool isLowest;
    };
    constexpr float root3 = 1.7320508f;
    auto unit = [root3](float x, float y) {
        return Point<float>(1.5f * (x + y), 0.5f * root3 * (x - y));
    };
    auto const octave = unit(static_cast<float>(keyboard.octave.x), static_cast<float>(keyboard.octave.y));
    auto const turn = -std::atan2(octave.y, octave.x); // the octave runs left to right
    auto const rotation = AffineTransform::rotation(turn);
    auto const captionHeight = 22;
    // CPSElementComponentV2 puts the name top left and, except for an Euler
    // genus, the note count below it
    auto const labelHeight = isEulerGenusTuningType() ? 30 : 64;
    auto const area = bounds.reduced(8).withTrimmedTop(labelHeight).withTrimmedBottom(captionHeight).toFloat();

    // Three octaves when the keys stay big enough to read. Otherwise fewer
    // octaves, but only when that makes the keys bigger: a keyboard that is
    // short of height gains nothing from losing octaves.
    std::vector<Hex> hexes;
    auto minX = 0.f, maxX = 0.f, minY = 0.f, maxY = 0.f, radius = 0.f;
    auto layOut = [&](std::pair<int, int> span) {
        hexes.clear();
        for(size_t i = 0; i < toneList.size(); i++) {
            auto const& ratio = toneList[i].ratio;
            // the keyboard is laid out from the scale's lowest tone
            HarmonicTemplate::Key k;
            auto const fromLowest = HarmonicTemplate::reduceOctave({ratio.num * scale.low.den,
                                                                    ratio.den * scale.low.num});
            if(! HarmonicTemplate::keyOf(scale, keyboard, fromLowest, k)) {
                continue;
            }
            auto const isLowest = sameRatio(ratio, scale.low);
            for(int reg = span.first; reg <= span.second; reg++) {
                auto const c = unit(static_cast<float>(k.x + reg * keyboard.octave.x),
                                    static_cast<float>(k.y + reg * keyboard.octave.y));
                auto const note = appNotes.find(std::make_pair(i, reg));
                hexes.push_back({i, note == appNotes.end() ? -1 : note->second, c.transformedBy(rotation), isLowest});
            }
        }
        if(hexes.empty()) {
            radius = 0.f;
            return;
        }
        minX = maxX = hexes[0].centre.x;
        minY = maxY = hexes[0].centre.y;
        for(auto const& h : hexes) {
            minX = jmin(minX, h.centre.x); maxX = jmax(maxX, h.centre.x);
            minY = jmin(minY, h.centre.y); maxY = jmax(maxY, h.centre.y);
        }
        radius = jlimit(4.f, 56.f, jmin(area.getWidth() / (maxX - minX + 2.f),
                                        area.getHeight() / (maxY - minY + 2.f)));
    };
    constexpr float readableRadius = 13.f;
    const std::pair<int, int> spans[] = {{lowRegister, highRegister}, {0, highRegister}, {0, 0}};
    layOut(spans[2]);
    auto const oneOctaveRadius = radius;
    for(auto const& span : spans) {
        layOut(span);
        if(radius >= readableRadius || radius >= 0.9f * oneOctaveRadius) {
            break;
        }
    }
    if(hexes.empty()) {
        return;
    }
    auto const originX = area.getCentreX() - radius * 0.5f * (minX + maxX);
    auto const originY = area.getCentreY() - radius * 0.5f * (minY + maxY);

    Path hexPath; // flat-topped, radius 1
    for(int i = 0; i < 6; i++) {
        auto const a = MathConstants<float>::pi / 3.f * static_cast<float>(i);
        auto const p = Point<float>(std::cos(a), std::sin(a));
        if(i == 0) hexPath.startNewSubPath(p); else hexPath.lineTo(p);
    }
    hexPath.closeSubPath();

#if JucePlugin_IsSynth
    auto vs = processor.getVoiceStates();
    auto const anyVoicePlaying = ! vs.noVoicesPlaying();
#endif

    for(auto const& h : hexes) {
        auto const& tone = toneList[h.tone];

        // is this key's note sounding?
        bool voice_is_playing = false;
        auto voice_rms = 0.f;
        if(h.nn >= 0) {
#if JucePlugin_IsSynth
            if(anyVoicePlaying) {
                for(unsigned long vsi = 0; vsi < WilsonicProcessorConstants::numVoices; vsi++) {
                    auto const v = vs.voiceState[vsi];
                    if(static_cast<int>(v.nn) == h.nn) {
                        voice_is_playing = true;
                        voice_rms = v.rms;
                        break;
                    }
                }
            }
#elif JucePlugin_IsMidiEffect
            float const rms = processor.getKeyboardRMSForNN(static_cast<unsigned long>(h.nn));
            if(rms > 0.f) {
                voice_is_playing = true;
                voice_rms = rms;
            }
#else
            jassertfalse;
#endif
        }

        auto const cx = originX + radius * h.centre.x;
        auto const cy = originY + radius * h.centre.y;
        auto const transform = AffineTransform::rotation(turn).scaled(0.94f * radius).translated(cx, cy);
        auto touch = hexPath;
        touch.applyTransform(transform);
        if(h.nn >= 0) {
            cache.hits.push_back({touch, h.nn}); // what makes keyboardNoteAt work
        }

        // the selected set is bright, the rest of what can sound is dimmer,
        // and a key with no note in the processor's tuning is dimmest
        auto const c_delta = voice_is_playing ? 12.f * voice_rms
                           : (tone.selected ? -2.f : (h.nn >= 0 ? -3.5f : -5.f));
        g.setColour(processor.getAppTuningModel()->colorForPitch01(tone.p01, 1.f, c_delta));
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
            g.drawText(String(tone.name), box, Justification::centred, false);
            if(twoLines) {
                auto const ratio = String(tone.ratio.num) + "/" + String(tone.ratio.den);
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
