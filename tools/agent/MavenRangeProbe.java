import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.apache.maven.artifact.versioning.DefaultArtifactVersion;
import org.apache.maven.artifact.versioning.VersionRange;

public class MavenRangeProbe {
    private static String decode(String value) {
        return new String(Base64.getDecoder().decode(value), StandardCharsets.UTF_8);
    }
    public static void main(String[] args) throws Exception {
        var in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        for (String line; (line = in.readLine()) != null;) {
            try {
                String[] fields = line.split("\t", -1);
                if (fields.length != 3) throw new IllegalArgumentException("three fields required");
                String spec = decode(fields[0]), version = decode(fields[1]), fallback = decode(fields[2]);
                var range = VersionRange.createFromVersionSpec(spec);
                boolean unbounded = range.getRestrictions().stream().anyMatch(r -> r.getLowerBound() == null && r.getUpperBound() == null);
                boolean direct = range.containsVersion(new DefaultArtifactVersion(version));
                boolean fallbackMatch = range.containsVersion(new DefaultArtifactVersion(fallback));
                System.out.println("ok\t" + unbounded + "\t" + direct + "\t" + fallbackMatch);
            } catch (Exception e) {
                System.out.println("error\t" + e.getClass().getSimpleName());
            }
        }
    }
}
