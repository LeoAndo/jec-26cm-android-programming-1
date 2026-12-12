package jp.ac.jec.a16miniguide;

public class GuideEntry {
    private final int imageId;
    private final String name;
    private final String description;

    public GuideEntry(int imageId, String name, String description) {
        this.imageId = imageId;
        this.name = name;
        this.description = description;
    }

    public int getImageId() {
        return imageId;
    }

    public String getName() {
        return name;
    }

    public String getDescription() {
        return description;
    }
}
