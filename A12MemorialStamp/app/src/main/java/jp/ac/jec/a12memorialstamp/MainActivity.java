package jp.ac.jec.a12memorialstamp;

import android.os.Bundle;
import android.view.View;
import android.view.animation.AnimationUtils;
import android.widget.Button;
import android.widget.TextView;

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

        var stampGuide = findViewById(R.id.stamp_guide);
        var stampPrint = findViewById(R.id.stamp_print);
        var txtStatus = (TextView) findViewById(R.id.txt_status);
        var btnStamp = (Button) findViewById(R.id.btn_stamp);
        var stampPress = AnimationUtils.loadAnimation(this, R.anim.stamp_press);

        btnStamp.setOnClickListener(v -> {
            stampGuide.setVisibility(View.INVISIBLE);
            stampPrint.setVisibility(View.VISIBLE);
            stampPrint.startAnimation(stampPress);
            txtStatus.setText(R.string.status_stamped);
            txtStatus.setTextColor(getColor(R.color.seal_red));
            btnStamp.setText(R.string.press_again);
        });
    }
}
