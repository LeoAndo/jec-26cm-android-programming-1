package jp.ac.jec.a12dialogsample;

import android.os.Bundle;

import androidx.activity.EdgeToEdge;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import com.google.android.material.bottomsheet.BottomSheetDialog;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.google.android.material.snackbar.Snackbar;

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

        var btnConfirm = findViewById(R.id.btnConfirm);
        var btnChooseColor = findViewById(R.id.btnChooseColor);

        btnConfirm.setOnClickListener(v -> {
            var alertDialog = new MaterialAlertDialogBuilder(this)
                    .setTitle("タイトル")
                    .setMessage("メモを保存しますか？")
                    .setPositiveButton("保存", (dialog, which) -> {
                        Snackbar.make(v, "「保存」を選びました", Snackbar.LENGTH_SHORT).show();
                    })
                    .setNegativeButton("キャンセル", (dialog, which) -> {
                        Snackbar.make(v, "キャンセルしました", Snackbar.LENGTH_SHORT).show();
                    });

            alertDialog.show();
        });

        var sheet = new BottomSheetDialog(this);
        sheet.setContentView(R.layout.sheet_color);
        var btnBlue = sheet.requireViewById(R.id.btnBlue);
        var btnOrange = sheet.requireViewById(R.id.btnOrange);

        btnChooseColor.setOnClickListener(v -> {
            sheet.show();
        });

        btnBlue.setOnClickListener(v -> {
            sheet.dismiss();
            Snackbar.make(btnChooseColor, "青を選びました", Snackbar.LENGTH_SHORT).show();
        });

        btnOrange.setOnClickListener(v -> {
            sheet.dismiss();
            Snackbar.make(btnChooseColor, "オレンジを選びました", Snackbar.LENGTH_SHORT).show();
        });

    }
}
