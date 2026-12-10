package jp.ac.jec.a15recyclerviewsample;

import android.os.Bundle;

import androidx.activity.EdgeToEdge;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;

import com.google.android.material.snackbar.Snackbar;

import java.util.ArrayList;
import java.util.concurrent.ThreadLocalRandom;

public class MainActivity extends AppCompatActivity {
    private int nextId = 1;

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

        var btnAdd = findViewById(R.id.btn_add);
        var btnUpdate = findViewById(R.id.btn_update);
        var btnDelete = findViewById(R.id.btn_delete);
        var recyclerView = (RecyclerView) findViewById(R.id.recycler_view);

        var items = new ArrayList<Item>();

        var adapter = new MyListAdapter();
        recyclerView.setAdapter(adapter);
        recyclerView.setLayoutManager(new LinearLayoutManager(this));

        btnAdd.setOnClickListener(v -> {
            var id = nextId;
            var newItem = new Item(id, "ロボット" + id + "号");
            items.add(newItem);
            adapter.submitList(new ArrayList<>(items));
            nextId = nextId + 1;
        });

        btnUpdate.setOnClickListener(v -> {
            if (items.isEmpty()) {
                Snackbar.make(v, "更新するデータがありません", Snackbar.LENGTH_LONG).show();
                return;
            }
            var index = ThreadLocalRandom.current().nextInt(items.size());
            var item = items.get(index);
            var id = item.getId();
            items.set(index, new Item(id, "更新しました ロボット" + id + "号"));
            adapter.submitList(new ArrayList<>(items));
        });

        btnDelete.setOnClickListener(v -> {
            if (items.isEmpty()) {
                Snackbar.make(v, "削除するデータがありません", Snackbar.LENGTH_LONG).show();
                return;
            }
            var index = ThreadLocalRandom.current().nextInt(items.size());
            items.remove(index);
            adapter.submitList(new ArrayList<>(items));
        });
    }
}
