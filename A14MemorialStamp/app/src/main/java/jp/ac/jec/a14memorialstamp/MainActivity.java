package jp.ac.jec.a14memorialstamp;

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

    private int stampCount = 0;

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

        var guides = new View[]{
                findViewById(R.id.stamp_guide_1),
                findViewById(R.id.stamp_guide_2),
                findViewById(R.id.stamp_guide_3)
        };
        var prints = new View[]{
                findViewById(R.id.stamp_print_1),
                findViewById(R.id.stamp_print_2),
                findViewById(R.id.stamp_print_3)
        };
        var txtProgress = (TextView) findViewById(R.id.txt_progress);
        var txtStatus = (TextView) findViewById(R.id.txt_status);
        var btnStamp = (Button) findViewById(R.id.btn_stamp);

        String[] stations = {
                getString(R.string.station_name),
                getString(R.string.takadanobaba_name),
                getString(R.string.mejiro_name)
        };
        btnStamp.setText(getString(R.string.press_at_station, stations[0]));

        btnStamp.setOnClickListener(v -> {
            if (stampCount == stations.length) {
                for (int i = 0; i < stations.length; i++) {
                    prints[i].clearAnimation();
                    prints[i].setVisibility(View.INVISIBLE);
                    guides[i].setVisibility(View.VISIBLE);
                }
                stampCount = 0;
                txtStatus.setText(R.string.status_empty);
                txtProgress.setVisibility(View.INVISIBLE);
            } else {
                guides[stampCount].setVisibility(View.INVISIBLE);
                prints[stampCount].setVisibility(View.VISIBLE);
                prints[stampCount].startAnimation(AnimationUtils.loadAnimation(this, R.anim.stamp_press));
                txtStatus.setText(getString(R.string.stamped_at_station, stations[stampCount]));
                stampCount++;
                txtProgress.setText(getString(R.string.card_progress, stampCount, stations.length));
                txtProgress.setVisibility(View.VISIBLE);
            }

            if (stampCount == stations.length) {
                txtStatus.setText(getString(R.string.status_complete, stations.length));
                btnStamp.setText(R.string.restart_route);
            } else {
                btnStamp.setText(getString(R.string.press_at_station, stations[stampCount]));
            }
        });
    }
}
