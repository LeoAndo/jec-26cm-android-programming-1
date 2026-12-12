package jp.ac.jec.a16miniguide;

import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.TextView;

import androidx.recyclerview.widget.RecyclerView;

import com.google.android.material.dialog.MaterialAlertDialogBuilder;

public class GuideAdapter extends RecyclerView.Adapter<GuideAdapter.VH> {
    private final GuideEntry[] entries;

    public GuideAdapter(GuideEntry[] entries) {
        this.entries = entries;
    }

    @Override
    public VH onCreateViewHolder(ViewGroup parent, int viewType) {
        var row = LayoutInflater.from(parent.getContext()).inflate(R.layout.list_item, parent, false);
        return new VH(row);
    }

    @Override
    public void onBindViewHolder(VH holder, int position) {
        var entry = entries[position];
        holder.imgEntry.setImageResource(entry.imageId);
        holder.txtName.setText(entry.name);
        holder.itemView.setOnClickListener(v -> new MaterialAlertDialogBuilder(v.getContext())
                .setTitle(entry.name)
                .setMessage(entry.description)
                .setPositiveButton(R.string.close, null)
                .show());
    }

    @Override
    public int getItemCount() {
        return entries.length;
    }

    static class VH extends RecyclerView.ViewHolder {
        final ImageView imgEntry;
        final TextView txtName;

        VH(View row) {
            super(row);
            imgEntry = row.findViewById(R.id.img_entry);
            txtName = row.findViewById(R.id.txt_name);
        }
    }
}
