package jp.ac.jec.a16miniguide;

import android.os.Bundle;

import androidx.activity.EdgeToEdge;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;

public class MainActivity extends AppCompatActivity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        setContentView(R.layout.activity_main);
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.main), (v, insets) -> {
            Insets systemBars = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            v.setPadding(systemBars.left, systemBars.top, systemBars.right, systemBars.bottom);
            return insets;
        });

        var recyclerView = (RecyclerView) findViewById(R.id.recycler_view);
        var entries = new GuideEntry[] {
                new GuideEntry(R.drawable.entry_01, "あんぱん", "てっぺんの黒ごまが目印。半分に割ると、あんこが顔を出します。"),
                new GuideEntry(R.drawable.entry_02, "メロンパン", "表面の格子模様を描きました。私はカリッとした端から食べるのが好きです。"),
                new GuideEntry(R.drawable.entry_03, "クロワッサン", "三日月のような形のパン。何層にも重なった生地を線で描きました。")
        };
        recyclerView.setLayoutManager(new LinearLayoutManager(this));
        recyclerView.setAdapter(new GuideAdapter(entries));
    }
}
