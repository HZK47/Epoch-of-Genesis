"""Regression tests for exact-candidate profile initialization anchors."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import packed_default_profile_probe as p

def fixtures():
    return {
     "packed:io.github.fishstiz.packed_packs.transform.mixin.overrides.OptionsMixin":'''public class T {
  private static boolean packed_packs$shouldCheckVersion(
    getLoadDefaultCondition: NO_OPTIONS_OR_VERSION_FILE: if_acmpne
  private void applyDefaultProfile(
    File.exists:()Z ifeq 22 packed_packs$shouldCheckVersion:()Z ifeq 83
    VersionState.getPreviousVersion:()I ifne 83 ProfileManager.clientResources:
    ProfileManager.getDefault: ifnull 83 java/util/List.clear: Profile.getPackIds:
    java/util/List.reversed: java/util/List.addAll:
    org.spongepowered.asm.mixin.injection.Inject(
      method=["<init>"]
      at=[@org.spongepowered.asm.mixin.injection.At(
        value="TAIL"
      )]
    )
  private boolean other(
}
value=[class Lnet/minecraft/client/Options;]''',
     "packed:io.github.fishstiz.packed_packs.config.DevConfig":'''class T {
  private static io.github.fishstiz.packed_packs.config.DevConfig lambda$static$0(
    NO_OPTIONS_OR_VERSION_FILE: setLoadDefaultCondition:
  static {};
    InvokeDynamic #0:get: JsonLoader.loadOrDefault:
}
BootstrapMethods:
 REF_invokeStatic io/github/fishstiz/packed_packs/config/DevConfig.lambda$static$0:''',
     "packed:io.github.fishstiz.packed_packs.config.DevConfig$ResourcePacks":'''class T {
  public io.github.fishstiz.packed_packs.config.DevConfig$ResourcePacks(
    NO_OPTIONS_FILE: loadDefaultCondition:
}''',
     "packed:io.github.fishstiz.packed_packs.config.VersionState":'''class T {
 String __version.json
  static {};
    JsonLoader.loadOrDefault: getfield version:I putfield previousVersion:I iconst_1 putfield version:I
}''',
     "defaults:net.blay09.mods.defaultoptions.resources.DefaultResourcePacksHandler":'''class T {
  public boolean shouldLoadDefaults(
    hasDefaults: ifeq DefaultOptionsJournal.load: String resource-packs DefaultOptionsJournal.contains: ifne
  public void loadDefaults(
    defaultResourcePacks: resolveConfiguredPacks: PackRepository.setSelected:
    Options.updateResourcePacks: DefaultOptionsJournal.load: DefaultOptionsJournal.markApplied:
  private void other(
}''',
     "defaults:net.blay09.mods.defaultoptions.mixin.OptionsMixin":'''class T {
  private void load(
    org.spongepowered.asm.mixin.injection.Inject(
      method=["load()V"] at=[@org.spongepowered.asm.mixin.injection.At(value="HEAD")]
    )
}
value=[class Lnet/minecraft/client/Options;]''',
    }

class ProfileProbeTests(unittest.TestCase):
    def test_complete_anchor_fixture(self):
        self.assertTrue(all(p.check_anchors(fixtures()).values()))
    def test_wrong_profile_skip_branch_rejected(self):
        x=fixtures();k="packed:io.github.fishstiz.packed_packs.transform.mixin.overrides.OptionsMixin"
        x[k]=x[k].replace("ifne 83","ifeq 83")
        with self.assertRaisesRegex(ValueError,"branch changed"):p.check_anchors(x)
    def test_injection_cannot_borrow_annotation_from_next_method(self):
        x=fixtures();k="packed:io.github.fishstiz.packed_packs.transform.mixin.overrides.OptionsMixin"
        x[k]=x[k].replace('    org.spongepowered.asm.mixin.injection.Inject(','  private void extra(\n    org.spongepowered.asm.mixin.injection.Inject(')
        with self.assertRaisesRegex(ValueError,"injection changed"):p.check_anchors(x)
    def test_wrong_config_supplier_link_rejected(self):
        x=fixtures();k="packed:io.github.fishstiz.packed_packs.config.DevConfig"
        x[k]=x[k].replace("DevConfig.lambda$static$0:","DevConfig.lambda$static$1:")
        with self.assertRaisesRegex(ValueError,"Supplier linkage"):p.check_anchors(x)
    def test_default_options_journal_guard_rejected(self):
        x=fixtures();k="defaults:net.blay09.mods.defaultoptions.resources.DefaultResourcePacksHandler"
        x[k]=x[k].replace("DefaultOptionsJournal.contains:","DefaultOptionsJournal.other:")
        with self.assertRaisesRegex(ValueError,"journal guard"):p.check_anchors(x)
    def test_rights_gate_precedes_archive_access(self):
        exists=Path.exists
        with patch.object(Path,"exists",autospec=True,side_effect=lambda x:x.name==".git" or exists(x)), \
             patch.object(p.artifact_rights,"load_current_policy",return_value={}), \
             patch.object(p.artifact_rights,"assert_allowed",side_effect=p.artifact_rights.RightsHoldError("held")), \
             patch.object(p.zipfile,"ZipFile") as opened:
            with self.assertRaises(p.artifact_rights.RightsHoldError):p.inspect(ROOT)
            opened.assert_not_called()

if __name__=="__main__":unittest.main()
