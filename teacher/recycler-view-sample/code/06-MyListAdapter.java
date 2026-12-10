package jp.ac.jec.a15recyclerviewsample;

import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.DiffUtil;
import androidx.recyclerview.widget.ListAdapter;
import androidx.recyclerview.widget.RecyclerView;

import com.google.android.material.snackbar.Snackbar;

public class MyListAdapter extends ListAdapter<Item, MyListAdapter.VH> {
    public MyListAdapter() {
        super(DIFF_CALLBACK);
    }

    @NonNull
    @Override
    public VH onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        var itemView =
                LayoutInflater.from(parent.getContext()).inflate(R.layout.list_item, parent, false);
        return new VH(itemView);
    }

    @Override
    public void onBindViewHolder(@NonNull VH holder, int position) {
        var item = getItem(position);
        holder.title.setText(item.getTitle());
    }

    class VH extends RecyclerView.ViewHolder {
        private final TextView title;

        VH(View itemView) {
            super(itemView);
            title = itemView.findViewById(R.id.title);

            itemView.setOnClickListener(v -> {
                int position = getBindingAdapterPosition();
                // 削除などで行の位置が分からなくなったら、ここで終了する。
                if (position == RecyclerView.NO_POSITION) {
                    return;
                }

                var clickedItem = getItem(position);
                Snackbar.make(v, clickedItem.getTitle() + "を選択しました", Snackbar.LENGTH_LONG).show();
            });
        }
    }

    private static final DiffUtil.ItemCallback<Item> DIFF_CALLBACK = new DiffUtil.ItemCallback<>() {
        @Override
        public boolean areItemsTheSame(@NonNull Item oldItem, @NonNull Item newItem) {
            return oldItem.getId() == newItem.getId();
        }

        @Override
        public boolean areContentsTheSame(@NonNull Item oldItem, @NonNull Item newItem) {
            return oldItem.equals(newItem);
        }
    };
}
