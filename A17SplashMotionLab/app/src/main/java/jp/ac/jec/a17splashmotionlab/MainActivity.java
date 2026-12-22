package jp.ac.jec.a17splashmotionlab;

import android.os.Bundle;

import androidx.activity.EdgeToEdge;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.splashscreen.SplashScreen;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

public class MainActivity extends AppCompatActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        SplashScreen splashScreen = SplashScreen.installSplashScreen(this);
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
        int rotationDegrees = 180; // 回転角度（度）
        boolean clockwise = false; // true は時計回り、false は反時計回り

        splashScreen.setOnExitAnimationListener(provider -> {
            android.view.View icon = provider.getIconView();
            float endAngle = clockwise ? rotationDegrees : -rotationDegrees;

            android.animation.ObjectAnimator animation = android.animation.ObjectAnimator.ofPropertyValuesHolder(
                    icon,
                    android.animation.PropertyValuesHolder.ofFloat(
                            android.view.View.ROTATION, 0f, endAngle),
                    android.animation.PropertyValuesHolder.ofFloat(
                            android.view.View.ALPHA, 1f, 0f));
            animation.setDuration(durationMs);
            animation.setInterpolator(new android.view.animation.LinearInterpolator());
            animation.addListener(new android.animation.AnimatorListenerAdapter() {
                @Override
                public void onAnimationEnd(android.animation.Animator animator) {
                    provider.remove();
                }
            });
            animation.start();
        });
        // ここまで：アニメーションツールでコピーしたコード
    }
}
