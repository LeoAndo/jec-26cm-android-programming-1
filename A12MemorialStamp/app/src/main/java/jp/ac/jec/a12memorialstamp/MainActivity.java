package jp.ac.jec.a12memorialstamp;

import android.os.Bundle;
import android.view.View;
import android.view.animation.AnimationUtils;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.TextView;

import androidx.activity.EdgeToEdge;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

public class MainActivity extends AppCompatActivity {

    private int stationIndex = 0;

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
        var txtProgress = (TextView) findViewById(R.id.txt_progress);
        var txtStation = (TextView) findViewById(R.id.txt_station);
        var txtStationLatin = (TextView) findViewById(R.id.txt_station_latin);
        var txtStampStation = (TextView) findViewById(R.id.txt_stamp_station);
        var imgStampSymbol = (ImageView) findViewById(R.id.img_stamp_symbol);
        var txtStatus = (TextView) findViewById(R.id.txt_status);
        var btnStamp = (Button) findViewById(R.id.btn_stamp);
        var stampPress = AnimationUtils.loadAnimation(this, R.anim.stamp_press);

        int[] names = {R.string.station_name, R.string.takadanobaba_name, R.string.mejiro_name};
        int[] latinNames = {R.string.station_latin, R.string.takadanobaba_latin, R.string.mejiro_latin};
        int[] symbols = {R.drawable.stamp_music, R.drawable.stamp_book, R.drawable.stamp_leaf};
        txtProgress.setText(getString(R.string.station_progress, stationIndex + 1, names.length));

        btnStamp.setOnClickListener(v -> {
            if (stampGuide.getVisibility() == View.VISIBLE) {
                stampGuide.setVisibility(View.INVISIBLE);
                stampPrint.setVisibility(View.VISIBLE);
                stampPrint.startAnimation(stampPress);
                txtStatus.setTextColor(getColor(R.color.seal_red));
                if (stationIndex == names.length - 1) {
                    txtStatus.setText(getString(R.string.status_complete, names.length));
                    btnStamp.setText(R.string.restart_route);
                } else {
                    txtStatus.setText(R.string.status_stamped);
                    btnStamp.setText(R.string.next_station);
                }
                return;
            }

            stationIndex++;
            if (stationIndex == names.length) {
                stationIndex = 0;
            }
            stampPrint.clearAnimation();
            stampPrint.setVisibility(View.INVISIBLE);
            stampGuide.setVisibility(View.VISIBLE);
            txtProgress.setText(getString(R.string.station_progress, stationIndex + 1, names.length));
            txtStation.setText(names[stationIndex]);
            txtStampStation.setText(names[stationIndex]);
            txtStationLatin.setText(latinNames[stationIndex]);
            imgStampSymbol.setImageResource(symbols[stationIndex]);
            txtStatus.setText(R.string.status_empty);
            txtStatus.setTextColor(getColor(R.color.station_muted));
            btnStamp.setText(R.string.press_stamp);
        });
    }
}
