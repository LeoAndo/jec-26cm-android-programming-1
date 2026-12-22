package jp.ac.jec.a17splashmotionlab;

import android.os.Bundle;

import androidx.activity.EdgeToEdge;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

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

        // ここから：アニメーションツールでコピーしたコード
        int durationMs = 750; // 再生時間（ミリ秒）
        int rotationDegrees = -180; // 回転角度（プラスで時計回り、マイナスで反時計回り）

        getSplashScreen().setOnExitAnimationListener(splashScreenView -> {
            var icon = splashScreenView.getIconView();
            if (icon == null) {
                splashScreenView.remove();
                return;
            }
            icon.animate()
                    .rotation(rotationDegrees)
                    .alpha(0f)
                    .setDuration(durationMs)
                    .withEndAction(() -> {
                        splashScreenView.remove();
                    })
                    .start();
        });
        // ここまで：アニメーションツールでコピーしたコード
    }
}
