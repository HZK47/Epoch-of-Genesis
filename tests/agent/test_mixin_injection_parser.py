"""Compile inert fixture classes and validate injection annotation extraction."""
import shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import mixin_injection_parser as parser

@unittest.skipUnless(shutil.which("javac"),"JDK required for static class fixtures")
class InjectionParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT/".tmp").mkdir(exist_ok=True)
        cls.holder=tempfile.TemporaryDirectory(dir=ROOT/".tmp",prefix="mixin-injection-")
        root=Path(cls.holder.name); src=root/"src"; out=root/"out"; out.mkdir()
        package=src/"org/spongepowered/asm/mixin/injection"; package.mkdir(parents=True)
        (package/"At.java").write_text('''package org.spongepowered.asm.mixin.injection;
import java.lang.annotation.*;
@Retention(RetentionPolicy.RUNTIME) public @interface At {
 String value(); String target() default ""; int ordinal() default -1;
}
''',encoding="utf-8")
        (package/"Inject.java").write_text('''package org.spongepowered.asm.mixin.injection;
import java.lang.annotation.*;
@Retention(RetentionPolicy.RUNTIME) @Target(ElementType.METHOD) public @interface Inject {
 String[] method(); At[] at(); boolean cancellable() default false;
}
''',encoding="utf-8")
        (package/"Redirect.java").write_text('''package org.spongepowered.asm.mixin.injection;
import java.lang.annotation.*;
@Retention(RetentionPolicy.CLASS) @Target(ElementType.METHOD) public @interface Redirect {
 String[] method(); At at();
}
''',encoding="utf-8")
        fixture=src/"Fixture.java"
        fixture.write_text('''import org.spongepowered.asm.mixin.injection.*;
public class Fixture {
 @Inject(method={"foo", "bar(I)V"}, at={@At(value="INVOKE",target="Lexample/T;call()V",ordinal=2)}, cancellable=true)
 private void injected() {}
 @Redirect(method={"foo"}, at=@At("HEAD"))
 private void redirected() {}
 @Inject(method={"second"}, at=@At("TAIL"))
 private void defaulted() {}
}
''',encoding="utf-8")
        args=["javac","-encoding","UTF-8","--release","21","-d",str(out),str(fixture)]
        args.extend(str(p) for p in sorted(package.glob("*.java")))
        result=subprocess.run(args,capture_output=True,text=True,timeout=30,check=False)
        if result.returncode:raise RuntimeError(result.stderr[:2000])
        cls.data=(out/"Fixture.class").read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_runtime_visible_and_invisible_are_scoped_to_each_method(self):
        entries={x["handler"]:x for x in parser.injections(self.data)}
        self.assertEqual({"injected","redirected","defaulted"},set(entries))
        self.assertEqual(["foo","bar(I)V"],entries["injected"]["selectors"])
        self.assertEqual("Inject",entries["injected"]["kind"])
        self.assertTrue(entries["injected"]["cancellable"])
        self.assertEqual([{"value":"INVOKE","target":"Lexample/T;call()V","ordinal":2}],entries["injected"]["at"])
        self.assertEqual(["foo"],entries["redirected"]["selectors"])
        self.assertEqual([{"value":"HEAD"}],entries["redirected"]["at"])
        self.assertIsNone(entries["defaulted"]["cancellable"])

    def test_truncated_and_non_class_inputs_fail_closed(self):
        for data in (b"",b"not a class",self.data[:-5]):
            with self.assertRaises(ValueError):parser.injections(data)

if __name__=="__main__":unittest.main()
