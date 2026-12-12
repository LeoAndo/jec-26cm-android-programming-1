package jp.ac.jec.a16miniguide;

public class GuideEntry {
    final int imageId;
    final String name;
    final String description;

    public GuideEntry(int imageId, String name, String description) {
        this.imageId = imageId;
        this.name = name;
        this.description = description;
    }
}
