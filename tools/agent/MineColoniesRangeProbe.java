import org.apache.maven.artifact.versioning.DefaultArtifactVersion;
import org.apache.maven.artifact.versioning.VersionRange;

/** Isolated Maven range check; never loads mod classes. */
public final class MineColoniesRangeProbe {
    public static void main(String[] args) throws Exception {
        if (args.length % 3 != 0) throw new IllegalArgumentException("Expected id, version, range triples");
        for (int i = 0; i < args.length; i += 3) {
            boolean contains = VersionRange.createFromVersionSpec(args[i + 2])
                    .containsVersion(new DefaultArtifactVersion(args[i + 1]));
            System.out.println(args[i] + "\t" + contains);
        }
    }
}
