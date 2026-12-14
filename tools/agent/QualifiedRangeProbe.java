import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.apache.maven.artifact.versioning.DefaultArtifactVersion;
import org.apache.maven.artifact.versioning.VersionRange;

/** Apply literal Maven version ranges; no mod classes are loaded. */
public final class QualifiedRangeProbe {
    public static void main(String[] args) throws Exception {
        var reader = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        String line;
        while ((line = reader.readLine()) != null) {
            var fields = line.split("\\t", -1);
            if (fields.length != 3 || !fields[0].matches("[0-9]+")) throw new IllegalArgumentException("Invalid input");
            String version = new String(Base64.getDecoder().decode(fields[1]), StandardCharsets.UTF_8);
            String range = new String(Base64.getDecoder().decode(fields[2]), StandardCharsets.UTF_8);
            try {
                boolean result = VersionRange.createFromVersionSpec(range).containsVersion(new DefaultArtifactVersion(version));
                System.out.println(fields[0] + "\t" + result);
            } catch (Exception e) {
                System.out.println(fields[0] + "\tparse_error");
            }
        }
    }
}
