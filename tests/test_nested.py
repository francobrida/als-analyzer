"""Plugins and samples that are not on the top level of a track."""

import factory
from als_analyzer.analyzers import cleanup, dependencies, plugins
from als_analyzer.parser import parse_als


def sample_ref(path):
    return f'<SampleRef><FileRef><Path Value="{path}"/></FileRef></SampleRef>'


def drum_rack(inner_devices):
    return (
        "<DrumGroupDevice><Branches><DrumBranch><DeviceChain><MidiToAudioDeviceChain>"
        f"<Devices>{inner_devices}</Devices>"
        "</MidiToAudioDeviceChain></DeviceChain></DrumBranch></Branches></DrumGroupDevice>"
    )


def simpler(*paths):
    parts = "".join(f"<MultiSamplePart>{sample_ref(p)}</MultiSamplePart>" for p in paths)
    return f"<OriginalSimpler><Player><MultiSampleMap><SampleParts>{parts}</SampleParts></MultiSampleMap></Player></OriginalSimpler>"


def parse(tmp_path, tracks):
    return parse_als(factory.write_als(tmp_path / "n.als", factory.als_xml(tracks)))


def test_plugin_and_simpler_samples_inside_a_rack(tmp_path):
    rack = drum_rack(simpler("C:/Lib/hat.wav") + factory.plugin("VST3", "Nested"))
    s = parse(tmp_path, factory.track("MidiTrack", 1, "Drums", devices=rack))
    assert [d.name for d in s.tracks[0].plugins] == ["Nested"]
    assert "Nested (VST3)" in plugins.analyze(s)[0].message
    assert s.tracks[0].samples == ("C:/Lib/hat.wav",)
    assert any("C:/Lib/hat.wav" in f.message for f in dependencies.analyze(s))
    # cleanup still counts only the top-level chain: one rack, not what is inside it.
    assert any("with 1 device(s)" in f.message for f in cleanup.analyze(s))


def test_samples_in_take_lanes_and_session_slots_are_found_once(tmp_path):
    take = factory.clip("audio", "take", 0, 4, path="C:/Lib/take.wav")
    slot = factory.clip("audio", "slot", 0, 4, path="C:/Lib/slot.wav")
    xml = factory.track("AudioTrack", 1, "Vox", clips=factory.clip("audio", "a", 0, 4, path="C:/Lib/take.wav"))
    extra = (
        f"<TakeLanes><TakeLanes><TakeLane><ClipAutomation><Events>{take}</Events></ClipAutomation></TakeLane></TakeLanes></TakeLanes>"
        f"<ClipSlotList><ClipSlot><ClipSlot><Value>{slot}</Value></ClipSlot></ClipSlot></ClipSlotList>"
    )
    s = parse(tmp_path, xml.replace("</AudioTrack>", extra + "</AudioTrack>"))
    assert s.tracks[0].samples == ("C:/Lib/take.wav", "C:/Lib/slot.wav")
    assert len(s.tracks[0].clips) == 1  # the other analyzers still see only the arrangement


def test_many_outside_samples_are_summarised_by_folder(tmp_path):
    paths = [f"C:/Lib/f{i % 5}/s{i}.wav" for i in range(40)]
    s = parse(tmp_path, factory.track("MidiTrack", 1, "Drums", devices=drum_rack(simpler(*paths))))
    warning = next(f for f in dependencies.analyze(s) if f.track == "Drums")
    assert "40 sample(s)" in warning.message and "in 5 folder(s)" in warning.message and "(+2 more)" in warning.message
    assert ".wav" not in warning.message
    assert sorted(paths) == warning.data["paths"]
